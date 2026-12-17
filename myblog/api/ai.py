# -*- coding: utf-8 -*-
"""v3.17.0：A 内容 AI —— 文章摘要 / 标签建议（复用「游戏收录」的 OpenAI 兼容配置）。

设计：
- 配置复用既有 Setting（games_llm_on / games_llm_base / games_llm_key_enc / games_llm_model），
  无需新增密钥与表结构。
- v3.24.0：生成结果改存**文章自己的列** `Post.ai_summary` / `Post.ai_tags`。
  原先存 Setting（键 `ai_summary_<post_id>` / `ai_tags_<post_id>`）虽「零表结构变更」，
  但那是把每篇一份的 UGC 塞进设置表：随文章数无限增长，还被 6 处
  `Setting.query.all()` 全表加载一起拖出来。UGC 挂在自己的行上才是正解。
- GET 公开只读（供前台展示）；POST 仅超管（全局 CSRF 保护）。
- 任何 LLM/网络异常都返回可读错误，绝不 500。
"""
import json
import re
import socket
import time
import urllib.error
import urllib.request
from datetime import datetime

from outbound import build_opener

from _time import utcnow
from flask import jsonify, session
from utils import get_setting, rate_limit
from utils.timeutil import fmt_bj
from backup_settings import decrypt_secret

from .common import api_bp
from models import db, User, visible_posts_query

# v6.3.0 稳定性参数：30s 与常见反向代理 60s 截断对齐（原 90s：前端 504 时后端仍在跑）
LLM_TIMEOUT = 30
LLM_RETRIES = 1
LLM_BACKOFF = 1.0
# 最近一次生成状态（Setting KV，单键 JSON：{last_ok_at, last_ok_post_id, last_err_at, last_err, last_err_post_id}）
AI_STATUS_KEY = "ai_llm_status"


# v3.24.0：原先的 `_setting_get` / `_setting_set`（专用于 ai_summary_<id> / ai_tags_<id>）
# 已随摘要改存 Post 列而移除——它们只服务那两个 UGC 键，留着就是死代码。
# 真正的站点设置读写一律用 utils.get_setting / admin 侧的既有写法。


# v3.17.7：摘要生成提示词提取为常量（后台「AI 摘要」管理页与 API 共用，保证口径一致）
AI_SUMMARY_SYSTEM = "你是中文技术博客编辑。输出简洁准确的中文摘要，不要客套话、不要 Markdown 标记。"
AI_SUMMARY_USER_TMPL = ("请为下面这篇文章写一段 120 字以内的中文摘要；然后另起一行，以「标签建议：」开头，"
                        "给出 3-5 个中文标签（用中文逗号分隔）。\n\n标题：{title}\n\n正文：\n{content}")


def _normalize_llm_base(base):
    """v3.17.8：兼容把完整端点填进 Base 的情况（如 .../v4/chat/completions），
    归一化为前缀，避免拼出 /chat/completions/chat/completions。"""
    b = (base or "").rstrip("/")
    if b.endswith("/chat/completions"):
        b = b[: -len("/chat/completions")]
    return b


def _llm_opener():
    """v4.7.4：统一出站 opener（**禁跟随 3xx**）。

    ⚠️ 这里**刻意不套私网过滤**：LLM base 由管理员自己配置，很多人会指向
    本机自建（Ollama / vLLM 跑在 127.0.0.1）。统一层的私网过滤是给
    「URL 不可信」的场景用的；管理员主动配置的地址属于**可信意图**，
    套上过滤会把「本地自建 LLM」这种正当用法打死。
    （`games.py` 的 LLM 审计本来就要求公网 base，那边的口径保持不变。）

    禁跟随 3xx 仍然必要：base 若被 302 到别处，响应内容会来自不可控的地址。
    """
    return build_opener(pinned=True)


def _llm_http_error_message(e):
    """把模型接口 HTTP 错误翻成可读原因（不泄露 Key / 请求体）。"""
    code = getattr(e, "code", 0)
    if code in (401, 403):
        return "模型鉴权失败（HTTP %s），请检查 API Key" % code
    if code == 404:
        return "模型接口或模型不存在（HTTP 404），请检查 Base URL / Model"
    if code == 429:
        return "触发模型限流（HTTP 429）"
    if 500 <= code < 600:
        return "模型服务异常（HTTP %s）" % code
    return "模型接口返回错误（HTTP %s）" % code


def _llm_chat(system, user, timeout=None):
    """OpenAI 兼容 /chat/completions。返回 (text, err)。

    v6.3.0 稳定化：
    - 默认超时 30s（调用方显式传 timeout 时仍尊重传入值）；
    - 网络错误 / 超时 / HTTP 429 / 5xx 自动重试 1 次（退避 1s）；4xx 不重试；
    - 错误信息尽量翻成可读原因，避免只丢一串异常类名。
    """
    if timeout is None:
        timeout = LLM_TIMEOUT
    if get_setting("games_llm_on", "0") != "1":
        return None, "LLM 未开启（后台「游戏收录 → ⚙️ LLM 审计配置」开关）"
    base = (get_setting("games_llm_base", "") or "").rstrip("/")
    enc = get_setting("games_llm_key_enc", "") or ""
    key = decrypt_secret(enc) if enc else ""
    model = get_setting("games_llm_model", "gpt-4o-mini")
    if not (base and key and model):
        return None, "LLM 未配置完整（Base / Key / Model）"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": user},
        ],
        "temperature": 0.3,
    }
    url = _normalize_llm_base(base) + "/chat/completions"
    for attempt in range(LLM_RETRIES + 1):
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
        )
        try:
            with _llm_opener().open(req, timeout=timeout) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            text = (data.get("choices") or [{}])[0].get("message", {}).get("content", "") or ""
            return text.strip(), ""
        except urllib.error.HTTPError as e:
            code = getattr(e, "code", 0)
            err = _llm_http_error_message(e)
            if (code == 429 or 500 <= code < 600) and attempt < LLM_RETRIES:
                time.sleep(LLM_BACKOFF)
                continue
            if attempt > 0:
                err = err + "（已重试 %d 次）" % attempt
            return None, err
        except (socket.timeout, TimeoutError, urllib.error.URLError, OSError) as e:
            reason = getattr(e, "reason", None) or e
            if isinstance(e, (socket.timeout, TimeoutError)):
                err = "请求超时（%ss）" % timeout
            else:
                err = "网络错误：%s" % str(reason)[:120]
            if attempt < LLM_RETRIES:
                time.sleep(LLM_BACKOFF)
                continue
            if attempt > 0:
                err = err + "（已重试 %d 次）" % attempt
            return None, err
        except Exception as e:
            return None, "%s: %s" % (type(e).__name__, str(e)[:140])
    return None, "生成失败"


_TAG_LINE_PREFIX = "标签建议"


def parse_ai_summary_reply(text):
    """把模型回复拆成 (摘要, 标签建议)。v6.3.0 容错解析。

    原实现只认「行首精确 `标签建议`」+ 全角冒号；模型一旦加粗（**标签建议：**）、
    带列表/引用前缀或改用半角冒号，标签就解析失败甚至整行混进摘要。
    现规则：
    - 任意行去掉行首 Markdown 修饰（# > - * • 空白）与全部 `**` 后，以「标签建议」
      开头即视为标签行；冒号（中/英文）及其后的空白都剥掉 → 标签串；
    - 其余非空行按原顺序组成摘要（保留原换行）；找不到标签行则整段都是摘要。
    """
    if not text:
        return "", ""
    summary_lines = []
    tag_sug = ""
    for raw in str(text).splitlines():
        line = raw.strip()
        if not line:
            continue
        probe = re.sub(r"^[#>\-*+•·\s]+", "", line).replace("**", "").strip()
        if probe.startswith(_TAG_LINE_PREFIX):
            rest = probe[len(_TAG_LINE_PREFIX):].lstrip(" `_~:：*").strip()
            if not tag_sug:
                tag_sug = rest
            continue
        summary_lines.append(line)
    return "\n".join(summary_lines).strip(), tag_sug


def _load_ai_status_raw():
    raw = get_setting(AI_STATUS_KEY, "") or ""
    if not raw:
        return {}
    try:
        st = json.loads(raw)
        return st if isinstance(st, dict) else {}
    except (TypeError, ValueError):
        return {}


def record_ai_status(ok, message="", post_id=None):
    """记下最近一次生成的结果（供后台展示「上次成功 / 上次失败 + 原因」）。

    写 Setting KV 单键（固定 1 行，不随文章数增长）；任何写失败都吞掉，绝不影响
    生成主流程 —— 状态可见是辅助能力，不能反过来成为新的失败点。
    """
    try:
        from models import Setting
        st = _load_ai_status_raw()
        now = utcnow().isoformat(timespec="seconds")
        if ok:
            st["last_ok_at"] = now
            st["last_ok_post_id"] = post_id
        else:
            st["last_err_at"] = now
            st["last_err"] = (message or "生成失败")[:200]
            st["last_err_post_id"] = post_id
        val = json.dumps(st, ensure_ascii=False)
        row = Setting.query.filter_by(key=AI_STATUS_KEY).first()
        if row:
            row.value = val
        else:
            db.session.add(Setting(key=AI_STATUS_KEY, value=val))
        db.session.commit()
    except Exception:  # noqa: BLE001  状态记录只是可观测性辅助，绝不影响主流程
        return


def get_ai_status():
    """读取最近一次生成状态（时间转成北京时间字符串，供模板直接展示）。"""
    st = _load_ai_status_raw()
    out = {"last_ok_at": "", "last_ok_post_id": st.get("last_ok_post_id"),
           "last_err_at": "", "last_err": st.get("last_err", "") or "",
           "last_err_post_id": st.get("last_err_post_id")}
    for src, dst in (("last_ok_at", "last_ok_at"), ("last_err_at", "last_err_at")):
        v = st.get(src)
        if v:
            try:
                out[dst] = fmt_bj(datetime.fromisoformat(v))
            except (TypeError, ValueError):
                out[dst] = str(v)
    return out


@api_bp.route("/ai/summary/<slug>", methods=["GET"])
def ai_summary_get(slug):
    # v3.18.5：可见性过滤。原实现是 Post.query.filter_by(slug=slug)，
    # 不含 published / in_trash / is_private 任何判定 → 任意 slug（含草稿、
    # 回收站、隐私空间）都能读到 ai_summary_<id> / ai_tags_<id>，
    # 构成「普通管理员/匿名访客读取超管私密文章摘要」的信息泄露通道。
    # 现统一走全站唯一真相源：匿名与普通用户看不到隐私文章，超管可见。
    uid = session.get("user_id")
    user = db.session.get(User, uid) if uid else None
    p = visible_posts_query(user=user).filter_by(slug=slug).first()
    if not p:
        return jsonify({"error": "文章不存在"}), 404
    # v3.24.0：摘要/标签改为读**文章自己的列**（Post.ai_summary / Post.ai_tags）。
    # 原先存在 Setting KV 的 ai_summary_<id> / ai_tags_<id>，属「UGC 当设置存」。
    return jsonify({
        "summary": p.ai_summary or "",
        "tags": p.ai_tags or "",
    })


@api_bp.route("/ai/summary/<slug>", methods=["POST"])
def ai_summary_make(slug):
    uid = session.get("user_id")
    u = db.session.get(User, uid) if uid else None
    if not u or not u.is_super:
        return jsonify({"error": "没有权限（仅超级管理员）"}), 403
    # 限流：每超管每小时最多 10 次生成（防误连点 / 成本失控）
    if not rate_limit("ai_summary_%s" % uid, limit=10, window=3600):
        return jsonify({"error": "生成过于频繁，请稍后再试"}), 429
    p = visible_posts_query().filter_by(slug=slug).first()
    if not p:
        return jsonify({"error": "文章不存在"}), 404
    content = (p.content or "").strip()
    if not content:
        return jsonify({"error": "正文为空，无法生成"}), 400

    text, err = _llm_chat(AI_SUMMARY_SYSTEM,
                          AI_SUMMARY_USER_TMPL.format(title=(p.title or ""), content=content[:6000]))
    if text is None:
        record_ai_status(False, err or "生成失败", p.id)
        return jsonify({"error": err or "生成失败"}), 502

    # v6.3.0：容错解析（加粗/前缀/半角冒号都能拆出标签；没有标签行时整段当摘要）
    summary, tag_sug = parse_ai_summary_reply(text)
    if not summary:
        record_ai_status(False, "模型返回为空", p.id)
        return jsonify({"error": "模型返回为空"}), 502

    # v3.24.0：写文章自己的列，不再写 Setting KV。
    # 失败时上面已提前返回 —— 既有 ai_summary / ai_tags 原样保留，不会被空结果覆盖。
    p.ai_summary = summary
    if tag_sug:
        p.ai_tags = tag_sug
    db.session.commit()
    record_ai_status(True, "", p.id)
    return jsonify({"ok": True, "summary": summary, "tags": tag_sug})
