# -*- coding: utf-8 -*-
"""v3.17.7：AI 摘要管理页（后台独立页面）。

- 列出全部已发布文章的摘要状态；单篇生成 / 重新生成 / 手动编辑 / 清除；批量补齐（限 3 篇/次，防请求超时）。
- LLM 复用「游戏收录」的 OpenAI 兼容配置（games_llm_*），本页只读展示状态；提示词与 API 共用同一常量。
- v3.24.0：摘要改存**文章自己的列** `Post.ai_summary` / `Post.ai_tags`（原先存在
  Setting KV 的 ai_summary_<id> / ai_tags_<id>，属「每篇一份的 UGC 塞进设置表」）。
  前台展示逻辑不变。
- 全部写操作 super_required + log_audit。
  v3.18.5：本页从 @super_required 提权为 @super_required——它会调用管理员自设的
  LLM Base 并外发正文，属敏感配置（与备份 / MCP / SMTP 同级），普通管理员不应触及。
"""
from flask import request, render_template, redirect, url_for, flash

from models import db, Post, User
from utils import get_setting
from ._helpers import admin_bp, super_required, log_audit, _current_user_or_none
from api.ai import (_llm_chat, AI_SUMMARY_SYSTEM, AI_SUMMARY_USER_TMPL,
                    get_ai_status, parse_ai_summary_reply, record_ai_status)


def _summary_of(p):
    """取文章的 AI 摘要。传 Post 对象（列表页已持有，避免 N+1 查询）。"""
    return (p.ai_summary or "") if p else ""


def _tags_of(p):
    """取文章的 AI 标签建议（同上）。"""
    return (p.ai_tags or "") if p else ""


def _generate_for(post):
    """为单篇文章生成摘要（含标签建议）；返回 (ok, msg)。失败绝不覆盖已有数据。"""
    content = (post.content or "").strip()
    if not content:
        return False, "正文为空，无法生成"
    text, err = _llm_chat(AI_SUMMARY_SYSTEM,
                          AI_SUMMARY_USER_TMPL.format(title=(post.title or ""), content=content[:6000]))
    if text is None:
        record_ai_status(False, err or "生成失败", post.id)
        return False, err or "生成失败"
    # v6.3.0：与 API 共用同一容错解析（加粗 / 前缀 / 中英文冒号 / 仅标签行）
    summary, tag_sug = parse_ai_summary_reply(text)
    if not summary:
        record_ai_status(False, "模型返回为空", post.id)
        return False, "模型返回为空"
    # v3.24.0：写文章自己的列，不再写 Setting KV。
    post.ai_summary = summary
    if tag_sug:
        post.ai_tags = tag_sug
    db.session.commit()
    record_ai_status(True, "", post.id)
    return True, summary


def _task_generate(post_id, user_id=None):
    """v6.3.0：后台任务——单篇生成摘要（由 tasks.submit 提供 app context）。"""
    post = db.session.get(Post, post_id)
    if not post:
        return {"ok": False, "msg": "文章不存在"}
    ok, msg = _generate_for(post)
    user = db.session.get(User, user_id) if user_id else None
    if ok:
        log_audit("generate", "post", post_id, "AI 摘要生成成功：%s" % msg[:80], user=user, success=True)
    else:
        log_audit("generate_fail", "post", post_id, "AI 摘要生成失败：%s" % msg[:120], user=user, success=False)
    return {"ok": ok, "msg": (msg or "")[:200], "post_id": post_id}


def _task_batch(user_id=None):
    """v6.3.0：后台任务——批量补齐未覆盖文章（每次最多成功 3 篇）。"""
    posts = Post.query.filter_by(published=True).order_by(Post.id.desc()).all()
    done, fail = 0, 0
    for p in posts:
        if done >= 3:
            break
        if _summary_of(p):
            continue
        ok, msg = _generate_for(p)
        user = db.session.get(User, user_id) if user_id else None
        log_audit("batch_generate" if ok else "batch_generate_fail", "post", p.id,
                  ("批量生成成功" if ok else ("批量生成失败：%s" % msg[:100])),
                  user=user, success=ok)
        if ok:
            done += 1
        else:
            fail += 1
    remain = sum(1 for p in posts if not _summary_of(p))
    return {"ok": True, "done": done, "fail": fail, "remain": remain}


@admin_bp.route("/ai-summary")
@super_required
def ai_summary():
    posts = Post.query.filter_by(published=True).order_by(Post.id.desc()).all()
    rows = [{"p": p, "summary": _summary_of(p), "tags": _tags_of(p)} for p in posts]
    llm = {
        "on": get_setting("games_llm_on", "0") == "1",
        "base": (get_setting("games_llm_base", "") or "").rstrip("/"),
        "model": get_setting("games_llm_model", "") or "",
        "has_key": bool(get_setting("games_llm_key_enc", "")),
    }
    covered = sum(1 for r in rows if r["summary"])
    # v6.3.0：上次成功/失败状态 + 后台任务 id（轮询进度）
    return render_template("admin/ai_summary.html", rows=rows, llm=llm,
                           total=len(rows), covered=covered,
                           ai_status=get_ai_status(),
                           task_id=(request.args.get("task") or "").strip())


@admin_bp.route("/ai-summary/generate/<int:post_id>", methods=["POST"])
@super_required
def ai_summary_generate(post_id):
    """v6.3.0：改为后台任务（原同步调用最长 90s，会占住 gunicorn 并发槽）。"""
    p = db.session.get(Post, post_id)
    if not p:
        flash("文章不存在")
        return redirect(url_for("admin.ai_summary"))
    import tasks as tasks_mod
    user = _current_user_or_none()
    tid, err = tasks_mod.submit("ai-summary-%d" % post_id, _task_generate,
                                post_id, user.id if user else None)
    if err:
        flash(err)
        return redirect(url_for("admin.ai_summary"))
    log_audit("generate_submit", "post", post_id, "AI 摘要后台任务已提交：%s" % tid, user=user)
    return redirect(url_for("admin.ai_summary", task=tid))


@admin_bp.route("/ai-summary/batch", methods=["POST"])
@super_required
def ai_summary_batch():
    """v6.3.0：批量补齐也走后台任务（原同步 3 篇 × 90s 必然拖垮请求）。"""
    import tasks as tasks_mod
    user = _current_user_or_none()
    tid, err = tasks_mod.submit("ai-summary-batch", _task_batch, user.id if user else None)
    if err:
        flash(err)
        return redirect(url_for("admin.ai_summary"))
    log_audit("batch_submit", "post", 0, "AI 摘要批量后台任务已提交：%s" % tid, user=user)
    return redirect(url_for("admin.ai_summary", task=tid))


@admin_bp.route("/ai-summary/save/<int:post_id>", methods=["POST"])
@super_required
def ai_summary_save(post_id):
    p = db.session.get(Post, post_id)
    if not p:
        flash("文章不存在")
        return redirect(url_for("admin.ai_summary"))
    text = (request.form.get("summary") or "").strip()
    tags = (request.form.get("tags") or "").strip()
    if text:
        p.ai_summary = text
    if tags:
        p.ai_tags = tags
    db.session.commit()
    log_audit("save", "post", post_id, "手动保存 AI 摘要", user=_current_user_or_none())
    flash("已保存")
    return redirect(url_for("admin.ai_summary"))


@admin_bp.route("/ai-summary/clear/<int:post_id>", methods=["POST"])
@super_required
def ai_summary_clear(post_id):
    # v3.24.0：清的是文章自己的列，不再是 Setting 行。
    p = db.session.get(Post, post_id)
    n = 0
    if p:
        for col in ("ai_summary", "ai_tags"):
            if getattr(p, col):
                setattr(p, col, None)
                n += 1
        db.session.commit()
    log_audit("clear", "post", post_id, "清除 AI 摘要", user=_current_user_or_none())
    flash("已清除")
    return redirect(url_for("admin.ai_summary"))


# ---------------------------------------------------------------- LLM 接口配置
# v4.14.0：游戏板块下线后，这段配置从 `admin/games.py` 搬到此处 ——
# **功能不能跟着游戏一起消失**：AI 摘要一直在用它（`api/ai.py` 读同一批键）。
# 键名保持 `games_llm_*` 不动：改键名会让存量部署的 Key 静默失效，
# 而这套配置是加密存的，迁移要解密再重新加密，收益为零、风险不小。

def _normalize_llm_base(raw):
    """归一化 OpenAI 兼容 Base：去掉末尾 `/`，兼容误填完整 `/chat/completions`。"""
    base = (raw or "").strip().rstrip("/")
    if base.endswith("/chat/completions"):
        base = base[: -len("/chat/completions")].rstrip("/")
    return base


@admin_bp.route("/ai-summary/llm-config", methods=["GET", "POST"])
@super_required
def ai_llm_config():
    """LLM 接口配置页（超管）：Base / Key / Model / 总开关。"""
    from models import Setting
    from backup_settings import encrypt_secret
    from outbound import safe_public_url

    def _set(k, v):
        s = Setting.query.filter_by(key=k).first()
        if s:
            s.value = v
        else:
            db.session.add(Setting(key=k, value=v))

    if request.method == "POST":
        base = _normalize_llm_base(request.form.get("base"))
        if base and not safe_public_url(base):
            flash("Base URL 必须是公网 http/https 地址（不允许内网/回环/保留地址）")
            return redirect(url_for("admin.ai_llm_config"))
        _set("games_llm_on", "1" if request.form.get("on") == "1" else "0")
        _set("games_llm_base", base)
        _set("games_llm_model", (request.form.get("model") or "").strip())
        new_key = (request.form.get("key") or "").strip()
        if new_key:
            _set("games_llm_key_enc", encrypt_secret(new_key))
        db.session.commit()
        log_audit("update", "setting", 0, "LLM 接口配置", user=_current_user_or_none())
        flash("已保存（Key 已加密存储）")
        return redirect(url_for("admin.ai_llm_config"))

    return render_template(
        "admin/llm_config.html",
        on=get_setting("games_llm_on", "0"),
        base=get_setting("games_llm_base", ""),
        model=get_setting("games_llm_model", "gpt-4o-mini"),
        key_masked="••••••" if get_setting("games_llm_key_enc", "") else "",
        ai_status=get_ai_status(),
    )
