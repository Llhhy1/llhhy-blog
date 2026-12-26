# -*- coding: utf-8 -*-
"""v4.7.5 生态统计：统计「有多少人在用本系统部署上线」。

**为什么需要它**
GitHub 侧只能看到 **fork 派生关系**（实测：本仓库 fork=1、star=2），而绝大多数
使用者是 `git clone` 完自己改的 —— GitHub 完全看不见他们。想知道真实使用量，
只有一条路：**由部署实例主动上报**。

**上报什么（严格受限）**
只有四样：`site_key`（随机安装 ID）、`url`、`version`、时间戳。
**绝不包含任何访客数据、文章内容、账号信息** —— 这是这个功能能成立的前提。

**谁上报给谁**
每个部署实例在设置里填「生态中心地址」，每小时发一次心跳。
**只有中心端会收到心跳、才有数据** —— 别的部署实例的注册表是空的。
这意味着「中心端」不需要特殊开关：你的站点开着接收 API，自然就是中心。

**信任边界（v4.7.6 起改为 opt-out）**
- **默认开启、可随时关闭** —— 后台「设置 → 🌐 生态统计」取消勾选即停止上报。
  默认值从「关」改为「开」的理由：不上报就**永远统计不到**（GitHub 只看得到 fork），
  而关闭入口始终存在，使用者仍然握有选择权。
- **关掉「公开展示」即匿名**：`listed=0` 时心跳**不带 url**，且中心端会把
  已存的 url 清空 —— 只计数、不留身份。
- 中心端注册表里的数据是**自报**的，任何人都能伪造 → 展示时必须如实标注。
"""
import datetime
import json
import logging
import re
import secrets

from _time import utcnow

logger = logging.getLogger(__name__)

# ---------- 设置项（全部走 Setting KV，不建表） ----------
KEY_OPT_IN = "ecosystem_opt_in"       # "1" = 参与（上报心跳）
KEY_CENTER = "ecosystem_center"       # 生态中心地址（空 = 不上报）
KEY_LISTED = "ecosystem_listed"       # "0" = 不公开列出我的站点
KEY_SITE_KEY = "ecosystem_site_key"   # 随机安装 ID（自动生成）

_SITE_KEY_RE = re.compile(r"^[0-9a-f]{16,64}$")
_MAX_URL = 300

# 内置默认中心。**「默认开启」要真的生效，就必须有一个默认中心** ——
# 否则新部署的实例 `ecosystem_center` 为空，opt-in 开了也一个请求都发不出去。
# 自部署者可在设置里改成自己的中心；留空即回退到这里。
DEFAULT_CENTER = "https://www.llhhy.cn"

# v6.5.0：在线判据与清理阈值收紧。
# 心跳每小时一次 —— 2 小时无心跳即视为离线（原 24h 太久：关站/取消上报后
# 还会在「站点数」里挂一整天，看起来很多人用其实没几个）。
ONLINE_HOURS = 2

# 自动清理阈值（小时）：超过 3 小时无心跳从注册表硬删。被删后对方下次心跳
# 会按原 site_key 重新登记（无副作用）；后台也可逐条删除/手动清理。
PRUNE_STALE_HOURS = 3

# 后台管理用 Setting 键（不建表、不改结构）：隐藏列表 + 最近一次核验结果。
KEY_HIDDEN = "ecosystem_hidden_sites"     # JSON 数组：管理员从公开展示里隐藏的 site_key
KEY_VERIFY = "ecosystem_verify_results"   # JSON 对象：site_key -> 最近一次核验结果


# ---------- 客户端侧 ----------


def site_key():
    """本机的随机安装 ID（首次调用时生成并落库）。

    ⚠️ **不绑 IP、不绑账号、不绑域名** —— 纯随机。
    它的唯一用途是让中心端把「同一个站点的多次心跳」认成一行（去重）。
    """
    from models import Setting
    from utils.settings import get_setting
    v = get_setting(KEY_SITE_KEY)
    if v and _SITE_KEY_RE.match(str(v).strip()):
        return str(v).strip()
    new = secrets.token_hex(16)
    try:
        row = Setting.query.filter_by(key=KEY_SITE_KEY).first()
        if row:
            row.value = new
        else:
            db_add_setting(KEY_SITE_KEY, new)
    except Exception as e:  # noqa: BLE001 （拿不到就临时用内存值，不影响主流程）
        logger.warning("[ECOSYSTEM] 生成 site_key 失败：%s", str(e)[:120])
    return new


def db_add_setting(key, value):
    """写一条 Setting（延迟到需要时 import，避免模块级循环依赖）。"""
    from models import db, Setting
    row = Setting.query.filter_by(key=key).first()
    if row:
        row.value = value
    else:
        db.session.add(Setting(key=key, value=value))
    db.session.commit()


def opt_in():
    """是否参与生态统计（**默认开启**，可在后台随时关闭）。"""
    from utils.settings import get_setting
    return str(get_setting(KEY_OPT_IN, "1")).strip() not in ("0", "false", "no", "off")


def listed():
    """是否愿意公开展示本站点（默认展示；作者可拒绝）。"""
    from utils.settings import get_setting
    return str(get_setting(KEY_LISTED, "1")).strip() not in ("0", "false", "no", "off")


def center_url():
    """生态中心地址（留空 = 回退内置默认中心 `DEFAULT_CENTER`）。"""
    from utils.settings import get_setting
    v = str(get_setting(KEY_CENTER, "") or "").strip()
    return v or DEFAULT_CENTER


def own_site_url():
    """本机的公开地址（上报用）。优先用设置里的站点 URL。"""
    from utils.settings import get_setting
    for key in ("site_url", "SITE_URL"):
        v = get_setting(key)
        if v and str(v).strip().lower().startswith(("http://", "https://")):
            return str(v).strip()[:_MAX_URL]
    # 退而求其次：用当前请求的 Host（由调用方传入更准，这里返回空）
    return ""


def _is_test_runtime():
    """当前是否处于测试 / CI 运行时。**是则绝不发真实心跳**。

    ⚠️ v4.7.6 把默认值翻成「开」之后暴露的回归：默认开启 + 真实 `DEFAULT_CENTER`
    意味着**任何在本地或 CI 里 `create_app()` 的进程**（pytest fixture、
    清数据用的辅助函数、GitHub Actions）都会往生产发真实心跳 —— 既污染站点注册表
    （实测一次 CI + 两次本地全量测试注入 5 条假站点），也让「站点数」虚高。

    写两道判据而不只靠一处：
      · `PYTEST_CURRENT_TEST` —— pytest 运行时一定存在，覆盖测试进程本身；
      · Flask 的 `TESTING` 配置 —— 覆盖「用测试配置起的应用」这类场景。
    """
    import os
    if os.environ.get("PYTEST_CURRENT_TEST"):
        return True
    try:
        from flask import current_app, has_app_context
        if has_app_context() and current_app.config.get("TESTING"):
            return True
    except Exception:  # noqa: BLE001, S110 （拿不到上下文就按「不是测试」处理）
        pass
    return False


def report_heartbeat(force=False):
    """向生态中心发一次心跳。**永不抛异常**（失败静默）。

    走 `outbound.open_url()` —— 统一出站层：禁跟随 3xx + 固定已校验的 IP。
    """
    if not opt_in():
        return False
    if not force and _is_test_runtime():
        # force=True 只给人工排障用（显式要求发一次），正常路径一律挡住
        return False
    center = center_url()
    if not center:
        return False
    # ⚠️ 中心地址必须是**公网** http/https —— 否则这个功能会被用来探测内网。
    from outbound import OutboundRejected, open_url, safe_public_url
    if not safe_public_url(center):
        logger.warning("[ECOSYSTEM] 生态中心地址未通过安全校验，已跳过上报")
        return False
    url = center.rstrip("/") + "/api/ecosystem/heartbeat"
    is_listed = listed()
    payload = {
        "site_key": site_key(),
        # ⚠️ **不公开列出 = 匿名**：这时连 url 都不发（URL 对个人博客就是身份）。
        "url": own_site_url() if is_listed else "",
        "version": _app_version(),
        "listed": is_listed,
    }
    try:
        with open_url(url, timeout=10, method="POST",
                      data=json.dumps(payload).encode("utf-8"),
                      headers={"Content-Type": "application/json"}) as resp:
            return 200 <= resp.status < 300
    except OutboundRejected:
        return False
    except Exception as e:  # noqa: BLE001 （心跳失败绝不影响站点运行）
        logger.info("[ECOSYSTEM] 心跳上报失败：%s", str(e)[:120])
        return False


def _app_version():
    try:
        from config import APP_VERSION
        return APP_VERSION
    except Exception:  # noqa: BLE001
        return ""


# ---------- 中心端侧 ----------


def receive_heartbeat(data):
    """中心端接收一次心跳 → `(是否接受, 说明)`。

    去重靠 `site_key`（唯一索引）。**不验证站点 URL 是否可达** ——
    那会让中心端变成一个「任意外部 URL 探测器」（SSRF），绝不做。
    """
    if not isinstance(data, dict):
        return False, "bad payload"
    key = str(data.get("site_key") or "").strip().lower()
    if not _SITE_KEY_RE.match(key):
        return False, "bad site_key"
    url = str(data.get("url") or "").strip()
    if url and not url.lower().startswith(("http://", "https://")):
        return False, "bad url"
    if len(url) > _MAX_URL:
        return False, "url too long"
    version = str(data.get("version") or "").strip()[:32]
    is_listed = bool(data.get("listed", True))

    from models import db, EcosystemSite
    now = utcnow()
    try:
        row = EcosystemSite.query.filter_by(site_key=key).first()
        if row:
            # 「不愿公开列出」= 匿名：连之前存过的 url 也一并清掉。
            # 只留 `url or row.url` 会让人以为关掉了，旧地址其实还躺在表里。
            row.url = url if is_listed else ""
            row.version = version or row.version
            row.listed = is_listed
            row.last_seen = now
        else:
            db.session.add(EcosystemSite(
                site_key=key, url=url, version=version, listed=is_listed,
                first_seen=now, last_seen=now))
        db.session.commit()
        return True, "ok"
    except Exception as e:  # noqa: BLE001
        db.session.rollback()
        logger.warning("[ECOSYSTEM] 写入站点注册表失败：%s", str(e)[:120])
        return False, "write failed"


# ---------- 后台管理元数据（Setting KV，不改表结构） ----------


def _load_json_setting(key, default):
    from utils.settings import get_setting
    raw = get_setting(key)
    if not raw:
        return default
    try:
        val = json.loads(raw)
    except Exception:  # noqa: BLE001
        return default
    return val if isinstance(val, type(default)) else default


def _save_json_setting(key, value):
    from models import db, Setting
    try:
        row = Setting.query.filter_by(key=key).first()
        payload = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        if row:
            row.value = payload
        else:
            db.session.add(Setting(key=key, value=payload))
        db.session.commit()
        return True
    except Exception as e:  # noqa: BLE001
        db.session.rollback()
        logger.warning("[ECOSYSTEM] 写入设置 %s 失败：%s", key, str(e)[:120])
        return False


def hidden_keys():
    """管理员隐藏的 site_key 集合（不参与任何公开统计与展示）。"""
    raw = _load_json_setting(KEY_HIDDEN, [])
    return {str(x) for x in raw if isinstance(x, str) and x}


def set_site_hidden(site_key, hidden):
    """隐藏 / 恢复某个站点（只影响公开展示与统计，不删数据）。"""
    keys = hidden_keys()
    if hidden:
        keys.add(str(site_key))
    else:
        keys.discard(str(site_key))
    return _save_json_setting(KEY_HIDDEN, sorted(keys)[:2000])


def verify_results():
    """最近一次人工核验结果：site_key -> {ok, status, message, checked_at}。"""
    raw = _load_json_setting(KEY_VERIFY, {})
    return raw if isinstance(raw, dict) else {}


def _record_verify(site_key, result):
    data = verify_results()
    data[str(site_key)] = {
        "ok": bool(result.get("ok")),
        "status": int(result.get("status") or 0),
        "message": str(result.get("message") or "")[:120],
        "checked_at": _bj_now("%Y-%m-%d %H:%M"),
    }
    if len(data) > 500:
        # 理论上限（行的数量级远小于它）；只保留插入顺序里最近的 500 条
        data = dict(list(data.items())[-500:])
    _save_json_setting(KEY_VERIFY, data)


def _bj_now(fmt="%Y-%m-%d %H:%M"):
    from utils.timeutil import fmt_bj
    return fmt_bj(utcnow(), fmt)


def forget_site_meta(site_key):
    """删除某站点时同步清掉它的隐藏标记与核验结果。"""
    sk = str(site_key)
    keys = hidden_keys()
    if sk in keys:
        keys.discard(sk)
        _save_json_setting(KEY_HIDDEN, sorted(keys))
    data = verify_results()
    if sk in data:
        data.pop(sk, None)
        _save_json_setting(KEY_VERIFY, data)


def cleanup_orphan_meta():
    """清掉注册表里已不存在站点的隐藏标记 / 核验记录。"""
    from models import db, EcosystemSite
    try:
        existing = {k for (k,) in db.session.query(EcosystemSite.site_key).all()}
    except Exception:  # noqa: BLE001
        return
    keys = hidden_keys()
    kept = keys & existing
    if kept != keys:
        _save_json_setting(KEY_HIDDEN, sorted(kept))
    data = verify_results()
    kept_verify = {k: v for k, v in data.items() if k in existing}
    if kept_verify != data:
        _save_json_setting(KEY_VERIFY, kept_verify)


# ---------- 后台单站管理：核验 / 删除 / 隐藏 ----------


def probe_site(url):
    """探测一个站点是否真实可达且是本系统（服务端出站，走统一 SSRF 防护）。

    返回 ``{"ok", "status", "message", "version"}``。**绝不抛异常**。
    请求目标固定为 ``{站点地址}/api/health``：
      - 走 `outbound.open_url`（仅 http/https、仅公网解析 IP、禁跟随 3xx、
        固定已校验 IP，防 DNS rebinding / 内网探测）；
      - 只读最多 4KB 响应体；超时 6s；
      - 不把原始异常/响应体回显给页面，只给简短可读结论。
    """
    out = {"ok": False, "status": 0, "message": "", "version": ""}
    u = (url or "").strip()
    if not u:
        out["message"] = "匿名站点未公开地址，无法验证"
        return out
    if not u.lower().startswith(("http://", "https://")):
        out["message"] = "站点地址不是 http/https，无法验证"
        return out
    target = u.rstrip("/") + "/api/health"
    import urllib.error
    from outbound import OutboundRejected, open_url
    status, raw = 0, b""
    try:
        with open_url(target, timeout=6, method="GET",
                      headers={"Accept": "application/json",
                               "User-Agent": "llhhy-blog-eco-verify/1.0"}) as resp:
            status = int(getattr(resp, "status", 0) or 0)
            raw = resp.read(4096)
    except OutboundRejected:
        out["message"] = "地址未通过出站安全校验（仅允许公网 http/https）"
        return out
    except urllib.error.HTTPError as e:
        status = int(e.code or 0)
        try:
            raw = e.read(4096)
        except Exception:  # noqa: BLE001
            raw = b""
    except Exception as e:  # noqa: BLE001
        name = type(e).__name__
        out["message"] = "无法连接（%s）" % (name[:40])
        return out

    data = None
    try:
        data = json.loads(raw.decode("utf-8", "replace"))
    except Exception:  # noqa: BLE001
        data = None
    if isinstance(data, dict):
        out["version"] = str(data.get("version") or "")[:32]
    out["status"] = status
    if status == 200 and isinstance(data, dict) and data.get("ok") is True:
        out["ok"] = True
        v = out["version"]
        out["message"] = "已验证可达" + ("（v%s）" % v if v else "")
    elif status == 503 and isinstance(data, dict) and data.get("ok") is False:
        out["message"] = "站点可达，但健康检查失败（数据库异常）"
    elif 200 <= status < 300:
        out["message"] = "可访问，但未返回本系统的健康检查响应（可能已停用或不是本系统）"
    elif status:
        out["message"] = "HTTP %d" % status
    else:
        out["message"] = "未收到有效响应"
    return out


def verify_site(row):
    """核验一条注册表记录并记录最近一次结果；返回 probe_site 的结果。"""
    res = probe_site(getattr(row, "url", "") or "")
    try:
        _record_verify(row.site_key, res)
    except Exception as e:  # noqa: BLE001
        # 记录失败不能拖垮核验结果本身，但保留一条日志便于排查。
        logger.warning("[ECOSYSTEM] 记录核验结果失败：%s", str(e)[:120])
    return res


def delete_site(site_id):
    """后台：删除单条注册表记录（并清掉其隐藏/核验元数据）。返回是否删除。"""
    from models import db, EcosystemSite
    try:
        row = db.session.get(EcosystemSite, site_id)
        if not row:
            return False
        sk = row.site_key
        db.session.delete(row)
        db.session.commit()
        forget_site_meta(sk)
        return True
    except Exception as e:  # noqa: BLE001
        db.session.rollback()
        logger.warning("[ECOSYSTEM] 删除站点记录失败：%s", str(e)[:120])
        return False


def _is_fresh(last_seen, now, hours):
    return bool(last_seen and last_seen >= now - datetime.timedelta(hours=hours))


def _ago_minutes(last_seen, now):
    if not last_seen:
        return None
    return max(0, int((now - last_seen).total_seconds() // 60))


def _ago_text(minutes):
    if minutes is None:
        return "—"
    if minutes < 1:
        return "刚刚"
    if minutes < 60:
        return "%d 分钟前" % minutes
    if minutes < 1440:
        return "%d 小时前" % (minutes // 60)
    return "%d 天前" % (minutes // 1440)


def empty_stats(active_hours=ONLINE_HOURS):
    """无数据 / 限流时的空壳（字段与 stats() 保持一致）。"""
    return {"total": 0, "active": 0, "online": 0, "listed": 0,
            "online_hours": active_hours, "active_hours": active_hours,
            "updated_at": _bj_now("%Y-%m-%d %H:%M:%S"), "sites": []}


def admin_snapshot():
    """后台生态管理页所需的全量快照（含离线行、隐藏标记、最近核验）。"""
    from models import EcosystemSite
    now = utcnow()
    hidden = hidden_keys()
    verify = verify_results()
    self_key = _stored_site_key()
    rows = []
    online = 0
    for r in EcosystemSite.query.all():
        fresh = _is_fresh(r.last_seen, now, ONLINE_HOURS)
        if fresh:
            online += 1
        mins = _ago_minutes(r.last_seen, now)
        rows.append({
            "id": r.id,
            "url": r.url or "",
            "site_key": r.site_key or "",
            "site_key_short": (r.site_key or "")[:10],
            "version": r.version or "",
            "listed": bool(r.listed),
            "hidden": r.site_key in hidden,
            "online": fresh,
            "is_self": bool(self_key and r.site_key == self_key),
            "first_seen": fmt_bj_safe(r.first_seen, "%Y-%m-%d %H:%M"),
            "last_seen": fmt_bj_safe(r.last_seen, "%Y-%m-%d %H:%M"),
            "ago_minutes": mins,
            "ago_text": _ago_text(mins),
            "verify": verify.get(r.site_key) if isinstance(verify.get(r.site_key), dict) else None,
        })
    rows.sort(key=lambda x: (0 if x["online"] else 1,
                             -(x["ago_minutes"] if x["ago_minutes"] is not None else 10 ** 9)))
    hidden_count = sum(1 for x in rows if x["hidden"])
    return {
        "rows": rows,
        "total_rows": len(rows),
        "online": online,
        "offline": len(rows) - online,
        "hidden": hidden_count,
        "online_hours": ONLINE_HOURS,
        "prune_hours": PRUNE_STALE_HOURS,
    }


def fmt_bj_safe(dt, fmt="%Y-%m-%d %H:%M"):
    from utils.timeutil import fmt_bj
    try:
        return fmt_bj(dt, fmt)
    except Exception:  # noqa: BLE001
        return ""


def stats(active_hours=ONLINE_HOURS, list_limit=60):
    """中心端公开统计：**只统计当前在线且未被管理员隐藏的站点**。

    v6.5.0 改口径：原先 `total` 统计所有历史行（含 40 天前已死的僵尸行），
    会让人觉得「很多人在用其实没有」。现在：
      - `total` / `active` / `online` 都只算「近 `active_hours` 小时内有心跳、
        且未被后台隐藏」的站点（含匿名站点，匿名只计数不展示）；
      - `listed` / `sites` 只含愿意公开展示（`listed=1`）的在线站点；
      - 时间统一按北京时间输出；离线行由 prune_stale_sites 按 3h 阈值自动清理。
    """
    from models import EcosystemSite
    now = utcnow()
    out = empty_stats(active_hours)
    out["updated_at"] = _bj_now("%Y-%m-%d %H:%M:%S")
    try:
        hidden = hidden_keys()
        recent = [r for r in EcosystemSite.query.all()
                  if r.site_key not in hidden and _is_fresh(r.last_seen, now, active_hours)]
        out["total"] = len(recent)
        out["active"] = len(recent)
        out["online"] = len(recent)
        shown = [r for r in recent if r.listed]
        shown.sort(key=lambda r: r.last_seen or now, reverse=True)
        out["listed"] = len(shown)
        for r in shown[:list_limit]:
            out["sites"].append({
                "url": r.url,
                "version": r.version,
                "first_seen": fmt_bj_safe(r.first_seen, "%Y-%m-%d %H:%M"),
                "last_seen": fmt_bj_safe(r.last_seen, "%Y-%m-%d %H:%M"),
                "ago_minutes": _ago_minutes(r.last_seen, now),
            })
    except Exception as e:  # noqa: BLE001
        logger.warning("[ECOSYSTEM] 统计失败：%s", str(e)[:120])
    return out


def _stored_site_key():
    """非生成式读取本机 site_key（仅用于 prune 时排除自身，避免误删自己）。

    与 site_key() 的区别：不落库生成，没设置就返回 None —— prune 是维护动作，
    不该因为它而凭空造出一个安装 ID。
    """
    from utils.settings import get_setting
    v = get_setting(KEY_SITE_KEY)
    if v and _SITE_KEY_RE.match(str(v).strip()):
        return str(v).strip()
    return None


def prune_stale_sites(stale_hours=PRUNE_STALE_HOURS, exclude_self=True):
    """中心端：删除超过 stale_hours 小时没有心跳的站点。

    心跳是每小时一次。v6.5.0 起默认阈值为 3 小时（原 24h 太久：僵尸行会一整天
    撑高「站点数」）；调度每小时执行一次，后台「生态管理」也可手动立即清理 / 逐条删除。
    硬删而不是「只不展示」，理由：
    - 注册表是自报数据，留一堆永远不跳的僵尸行只会虚高「站点数」；
    - 中心站自己每小时给自己心跳，永远保鲜；`exclude_self` 再上一道闸，
      即使某次心跳偶发失败也不会把自己误删。

    返回被删除的条数。
    """
    from models import db, EcosystemSite
    cutoff = utcnow() - datetime.timedelta(hours=stale_hours)
    try:
        q = EcosystemSite.query.filter(EcosystemSite.last_seen < cutoff)
        if exclude_self:
            sk = _stored_site_key()
            if sk:
                q = q.filter(EcosystemSite.site_key != sk)
        n = q.delete(synchronize_session=False)
        if n:
            db.session.commit()
            cleanup_orphan_meta()
        return n or 0
    except Exception as e:  # noqa: BLE001
        db.session.rollback()
        logger.warning("[ECOSYSTEM] 清理离线站点失败：%s", str(e)[:120])
        return 0
