# -*- coding: utf-8 -*-
"""极简写作页（v6.2.0）：一个大框 + 发布，其余字段折叠在 <details> 里。

设计：
- **只改写作层**：所有字段仍走同一个 `create_post_core`（与 /admin/post/new、MCP 同源），
  内容模型 / 推荐接口（related、also-viewed）/ 搜索 / 通知 / 版本历史零改动。
- **默认推导全部是本地确定性规则**（零网络、零 AI）：
  - 标题缺省 → 正文首个非空行（去 Markdown 前缀，截 30 字）
  - 摘要缺省 → 正文纯文本前 120 字
  - 封面缺省 → 正文首个图片 URL
  - slug / 字数 / 阅读时长 → create_post_core 既有逻辑
- 发布后 302 回 `/admin/write?ok=<id>`（留在本页继续写；PRG 防重复提交）。
- 权限分层与 `/admin/post/new` 完全一致：普通登录用户可发；`is_pinned` 仅 admin_role；
  `is_private` / `reward_*` 仅 super。
"""
import re

from flask import flash, redirect, render_template, request, session, url_for

from models import Category, Post, Series, Tag, User, db

from ._helpers import _parse_scheduled, admin_bp, create_post_core, login_required
from .taxonomy import _ensure_category_by_name, _ensure_series_by_name

_TITLE_MAX = 30
_EXCERPT_MAX = 120

# Markdown 行首前缀：标题井号 / 引用 / 无序列表 / 有序列表（有界量词，线性；仅作用于单行）
_MD_LINE_PREFIX = re.compile(r"^\s{0,3}(?:#{1,6}\s+|>\s?|[-*+]\s+|\d+[.)]\s+)")
_MD_INLINE = re.compile(r"[*_`~]+")


def _iter_md_images(s):
    """线性扫描 Markdown 图片 `![alt](url "title")`，产出 (start, end, url)。

    v6.2.0 CodeQL 修复：原正则 `!\\[[^\\]]*\\]\\(([^)\\s]+)...` 在未闭合的
    `![x](![x](...` 上平方级回溯（ReDoS）。单趟状态推进保证 O(n)。
    """
    n = len(s)
    i = 0
    while i < n - 1:
        if not (s[i] == "!" and s[i + 1] == "["):
            i += 1
            continue
        j = i + 2
        while j < n and s[j] != "]":
            j += 1
        if j >= n:
            return
        if j + 1 >= n or s[j + 1] != "(":
            i = j + 1
            continue
        k = j + 2
        while k < n and s[k] != ")":
            k += 1
        if k >= n:
            return
        inner = s[j + 2:k]
        parts = inner.split(None, 1)
        url = parts[0] if parts else ""
        rest = parts[1].strip() if len(parts) > 1 else ""
        # 与原正则对齐：可选 title 只接受双引号包裹且内部无引号
        title_ok = (not rest) or (
            len(rest) >= 2 and rest[0] == '"' and rest[-1] == '"'
            and '"' not in rest[1:-1]
        )
        if url and title_ok:
            yield i, k + 1, url
            i = k + 1
            continue
        i = k
    return


def _iter_html_image_urls(s):
    """线性扫描 `<img ... src="...">`，产出 (start, url)。"""
    n = len(s)
    low = s.lower()
    i = 0
    while i < n:
        if not low.startswith("<img", i):
            i += 1
            continue
        j = i + 4
        if j < n and (low[j].isalnum() or low[j] == "_"):
            i = j
            continue
        end = j
        while end < n and s[end] != ">":
            end += 1
        if end >= n:
            return
        tag_low = low[j:end]
        tag_raw = s[j:end]
        idx = 0
        while True:
            p = tag_low.find("src", idx)
            if p == -1:
                break
            idx = p + 3
            # \bsrc= 的单词边界：前一字符不能是字母数字/下划线
            if p > 0 and (tag_low[p - 1].isalnum() or tag_low[p - 1] == "_"):
                continue
            q = p + 3
            while q < len(tag_low) and tag_low[q].isspace():
                q += 1
            if q >= len(tag_low) or tag_low[q] != "=":
                continue
            q += 1
            while q < len(tag_low) and tag_low[q].isspace():
                q += 1
            if q >= len(tag_low) or tag_low[q] not in "\"'":
                continue
            quote = tag_low[q]
            r = q + 1
            while r < len(tag_low) and tag_low[r] != quote:
                r += 1
            if r <= q + 1:
                continue
            yield i, tag_raw[q + 1:r]
            break
        i = end + 1


def _strip_code_blocks(s):
    """去掉成对的 ``` 代码块（手写线性扫描，替代 `.*?` 非贪婪正则）。"""
    n = len(s)
    out = []
    last = 0
    i = 0
    while i < n - 2:
        if s[i] == "`" and s[i + 1] == "`" and s[i + 2] == "`":
            j = i + 3
            while j < n - 2 and not (s[j] == "`" and s[j + 1] == "`" and s[j + 2] == "`"):
                j += 1
            if j >= n - 2:
                break
            out.append(s[last:i])
            out.append(" ")
            last = i = j + 3
            continue
        i += 1
    out.append(s[last:])
    return "".join(out)


def _strip_md_images(s):
    """去掉 Markdown 图片整段（`![](...)` 替换为空格）。"""
    out = []
    last = 0
    for start, end, _ in _iter_md_images(s):
        out.append(s[last:start])
        out.append(" ")
        last = end
    out.append(s[last:])
    return "".join(out)


def _strip_md_links(s):
    """把 `[文字](url)` 替换为 `文字`（线性扫描，防 ReDoS）。"""
    n = len(s)
    out = []
    last = 0
    i = 0
    while i < n:
        if s[i] != "[":
            i += 1
            continue
        j = i + 1
        while j < n and s[j] != "]":
            j += 1
        if j >= n:
            break
        if j + 1 >= n or s[j + 1] != "(":
            i = j + 1
            continue
        k = j + 2
        while k < n and s[k] != ")":
            k += 1
        if k >= n:
            break
        out.append(s[last:i])
        out.append(s[i + 1:j])
        last = i = k + 1
    out.append(s[last:])
    return "".join(out)


def _strip_html_tags(s):
    """去掉 `<...>` 样式标签（线性扫描，替代 `<[^>]+>` 正则）。"""
    n = len(s)
    out = []
    last = 0
    i = 0
    while i < n:
        if s[i] != "<":
            i += 1
            continue
        j = i + 1
        while j < n and s[j] != ">":
            j += 1
        if j >= n:
            break
        if j == i + 1:  # "<>" 不算标签（与原 [^>]+ 一致）
            i = j
            continue
        out.append(s[last:i])
        out.append(" ")
        last = i = j + 1
    out.append(s[last:])
    return "".join(out)


def _plain_text(content):
    """Markdown → 上一个够用的纯文本（只去常见噪声，不做完整渲染）。"""
    s = content or ""
    s = _strip_code_blocks(s)          # 代码块
    s = _strip_md_images(s)            # 图片整段去掉
    s = _strip_md_links(s)             # 链接留文字
    s = re.sub(r"^\s{0,3}#{1,6}\s*", "", s, flags=re.M)    # 标题井号
    s = re.sub(r"^\s{0,3}(?:>\s?|[-*+]\s+|\d+[.)]\s+)", "", s, flags=re.M)
    s = re.sub(r"`([^`]*)`", r"\1", s)                     # 行内代码
    s = _MD_INLINE.sub("", s)
    s = _strip_html_tags(s)            # HTML 标签
    return re.sub(r"\s+", " ", s).strip()


def derive_title(content, limit=_TITLE_MAX):
    """标题缺省：取正文首个非空行，去 Markdown 前缀，截到 limit 字。"""
    for raw in (content or "").splitlines():
        line = _MD_LINE_PREFIX.sub("", raw).strip()
        line = _MD_INLINE.sub("", line).strip()
        if not line:
            continue
        return re.sub(r"\s+", " ", line)[:limit]
    return ""


def derive_excerpt(content, limit=_EXCERPT_MAX):
    """摘要缺省：正文纯文本前 limit 字。"""
    return _plain_text(content)[:limit]


def _safe_image_url(u):
    """只接受 http(s) 或站内相对路径 —— 自动推导的 cover 不引入 javascript:/data: 方案。"""
    u = (u or "").strip()
    if u.lower().startswith(("http://", "https://")) or u.startswith("/"):
        return u
    return ""


def extract_first_image(content):
    """封面缺省：正文首个图片 URL（Markdown 或 <img src>），没有返回空串。"""
    s = content or ""
    hits = [(start, url) for start, _, url in _iter_md_images(s)]
    hits += list(_iter_html_image_urls(s))
    for _, url in sorted(hits):
        safe = _safe_image_url(url)
        if safe:
            return safe
    return ""


def _form_int(name):
    v = (request.form.get(name) or "").strip()
    return int(v) if v.isdigit() else None


@admin_bp.route("/write", methods=["GET", "POST"])
@login_required
def quick_write():
    """极简写作页：只写正文即可发布；折叠区保留全部高级字段。"""
    user = db.session.get(User, session.get("user_id"))

    if request.method == "POST":
        content = request.form.get("content") or ""
        if not content.strip():
            flash("写点什么吧——正文是空的，发不出去。")
            return redirect(url_for("admin.quick_write"))

        title = (request.form.get("title") or "").strip() or derive_title(content) or "无标题"
        summary = (request.form.get("summary") or "").strip() or derive_excerpt(content)
        cover = (request.form.get("cover") or "").strip() or extract_first_image(content)

        # 高级区：字段名与 /admin/post/new 一致，复用同一套就地新建/落库逻辑
        new_category_name = (request.form.get("new_category_name") or "").strip()
        category_id = (_ensure_category_by_name(new_category_name) if new_category_name
                       else _form_int("category_id"))
        new_series_name = (request.form.get("new_series_name") or "").strip()
        series_id = (_ensure_series_by_name(new_series_name) if new_series_name
                     else _form_int("series_id"))

        # 发布态：模板里 checkbox 在 hidden("off") 之前 —— 勾选时提交 ["on","off"] → get() 得 "on"；
        # 未勾只提交 ["off"]；字段完全缺席（脚本/测试最小提交）时按默认发布处理。
        published = (request.form.get("published", "on") == "on")
        scheduled_at = _parse_scheduled(request.form.get("scheduled_at"))
        # 置顶权限分层（与 new_post 同）：仅管理员/超管；普通用户表单里的 is_pinned 一律忽略
        is_pinned = (request.form.get("is_pinned") == "on") and bool(user and user.is_admin_role)
        is_private = (request.form.get("is_private") == "on") and bool(user and user.is_super)
        reward_enabled = (request.form.get("reward_enabled") == "on") and bool(user and user.is_super)
        reward_qr = (request.form.get("reward_qr") or "").strip() if reward_enabled else ""

        post = create_post_core(
            title=title, content=content, summary=summary, cover=cover,
            category_id=category_id, tags=request.form.get("tags", ""),
            series_id=series_id,
            seo_description=(request.form.get("seo_description") or "").strip(),
            seo_keywords=(request.form.get("seo_keywords") or "").strip(),
            published=published, scheduled_at=scheduled_at,
            author_id=session.get("user_id"),
            is_pinned=is_pinned, is_private=is_private,
            reward_enabled=reward_enabled, reward_qr=reward_qr,
            lang=(request.form.get("lang") or "zh").strip() or "zh",
            translation_group=(request.form.get("translation_group") or "").strip(),
        )
        if post.scheduled_at is not None and not post.published:
            flash("已设为定时发布，到点自动公开")
        else:
            flash("已发布：%s" % post.title)
        return redirect(url_for("admin.quick_write", ok=post.id))

    ok_post = None
    ok_id = request.args.get("ok", type=int)
    if ok_id:
        p = db.session.get(Post, ok_id)
        if p and (user and (user.is_admin_role or p.author_id == session.get("user_id"))):
            ok_post = p
    cats = Category.query.order_by(Category.id).all()
    series = Series.query.order_by(Series.sort).all()
    all_tags = [t.name for t in Tag.query.order_by(Tag.name).all()]
    return render_template("admin/write.html", ok_post=ok_post, cats=cats, series=series,
                           all_tags=all_tags, current_user=user)
