# -*- coding: utf-8 -*-
"""接口文档结构化构建器（`GET /api/docs` 的数据源）。

`myblog/API.md` 是唯一权威的接口清单（由 `tests/test_api_doc_sync.py` 与真实路由
逐条比对）。本模块把它解析为结构化数据（指南 / 模块 / 接口 / 字段），供前台
`/docs` 页渲染成「分页式」参考手册，而不是把整份 markdown 一次性铺出来。

## 两个不变量

1. **内容不丢**：正文、字段说明、代码块、表格、模块导语、非接口小节的说明性文字
   全部保留并经过 `utils.render_markdown`（markdown → bleach 白名单）清洗；
2. **跟着运行时走**：构建时额外接收当前 Flask `url_map` 的接口清单 —— 文档里
   尚未收录、但运行时已经存在的 `/api/*`（含后台 JSON 接口）会被自动收进目录，
   并标注 `auto: true`，说明文字取视图函数 docstring。改了路由忘了写文档时，
   页面也不会比代码慢一拍（CI 的同步守卫仍会提醒补齐正式条目）。

## 为什么不在渲染时逐字段做重度 markdown

字段值绝大多数是单行内联文本；为控制首次构建耗时，整篇指南只在切页时渲染一次，
字段的续行（嵌套列表 / 表格）先做缩进归一化，再统一走同一条清洗链路。
"""
import re

# 与 tests/test_api_doc_sync.py 的后台 JSON 接口清单保持一致：这些 `/admin/*`
# 路由返回 JSON（被后台页面 fetch），虽然不在 `/api/*` 前缀下，同样属于接口文档。
ADMIN_JSON_FUNCS = {
    "album_media_picker", "slug_preview", "media_to_album", "autosave_post",
    "upload", "upload_chunk_init", "upload_chunk_part", "upload_chunk_complete",
    "upload_chunk_abort", "seo_status", "seo_preview", "seo_selfcheck",
    "task_status", "mcp_services_toggle", "mcp_services_update",
    "mcp_services_delete", "mcp_instruction",
}

# 指南章节的稳定 slug（写进 URL 的 `?p=`，不随排版改动变化）
GUIDE_IDS = {
    "通用约定": "conventions",
    "模块结构": "architecture",
    "如何新增一个 API": "contributing",
    "常见错误码速查": "errors",
    "SSR 页面与订阅源": "ssr",
}
# 指南在导航里的展示顺序（与源码书写顺序解耦：先读约定，再看结构，最后查错）
GUIDE_ORDER = ["conventions", "architecture", "contributing", "ssr", "errors"]

_SECTION_SPLIT_RE = re.compile(r"^## (.+)$", re.M)
_H3_SPLIT_RE = re.compile(r"^### (.+)$", re.M)
_ENTRY_RE = re.compile(
    r"^`([A-Z]+(?:\s*,\s*[A-Z]+)*)\s+(/[^`]+)`\s*—\s*(.+?)\s*$"
)
_MODULE_TITLE_RE = re.compile(r"^(.+?)\s+/([A-Za-z0-9][A-Za-z0-9/-]*)$")
_META_RE = re.compile(
    r"^>\s*版本：\*\*v?([0-9][0-9A-Za-z.\-+]*)\*\*(.*)$", re.M
)
_FIELD_RE = re.compile(r"^- ([^：:\n]{1,16})[：:]\s*([\s\S]*)$")
_AUTH_RE = re.compile(r"^(仅超管|超管|管理员及以上|管理员|登录|公开|密钥鉴权)")


def endpoint_id(methods, path):
    """稳定的页面 id：`get-api-auth-me` / `post-put-api-mobile-post-int-post-id`。"""
    raw = "-".join(methods).lower() + "-" + path.lower()
    raw = raw.replace("<", "-").replace(">", "-").replace(":", "-")
    return re.sub(r"[^a-z0-9]+", "-", raw).strip("-")


def _render(md_text):
    """统一走正文渲染出口（markdown + bleach 白名单清洗）。"""
    from utils import render_markdown
    text = (md_text or "").strip()
    if not text:
        return ""
    return render_markdown(text)


def _strip_trailing_rule(md_text):
    return re.sub(r"\n+\s*---+\s*$", "", (md_text or "").rstrip())


_BOLD_LABEL_RE = re.compile(r"^\*\*[^*\n]{1,20}\*\*$")


def _strip_bold_group_labels(md_text):
    """去掉只含加粗分组标签（如 `**概览**`、`**文章**`）的独立行。

    这些行在 API.md 的移动端章节里是给接口分组用的导航标签，不是正文；
    前端按模块目录/卡片分组后，它们留在字段页脚或模块导语里会变成多余文字。
    """
    return "\n".join(
        line for line in (md_text or "").splitlines()
        if not _BOLD_LABEL_RE.match(line.strip())
    ).strip()


def _clean_label(label):
    return label.replace("*", "").strip()


def _normalize_field_value(first, cont_lines):
    """字段值归一化：把缩进 2 空格的嵌套列表 / 表格提到块级，保证 markdown 正确渲染。

    连续的表格行 / 列表项之间**不能**补空行（会把同表拆成多个表、把列表拆散），
    只在「普通文本 → 表格 / 列表」的切换点补一个空行。
    """
    out = [first.strip()]
    prev_kind = "text"

    def kind_of(stripped):
        if stripped.startswith("|"):
            return "table"
        if stripped.startswith(("- ", "* ")) or re.match(r"^\d+\.\s", stripped):
            return "list"
        if stripped.startswith("> "):
            return "quote"
        return "text"

    for raw in cont_lines:
        line = raw.rstrip()
        if not line.strip():
            if out and out[-1] != "":
                out.append("")
            prev_kind = "blank"
            continue
        stripped = line.lstrip()
        kind = kind_of(stripped)
        if kind in ("table", "list", "quote"):
            if prev_kind != kind and out and out[-1] != "":
                out.append("")
            out.append(stripped)
            prev_kind = kind
        else:
            out.append(stripped)
            prev_kind = "text"
    return "\n".join(out).strip()


def _parse_auth(raw_value):
    """`鉴权：公开（需 CSRF…）` → `{level, label, detail_html}`。"""
    raw = (raw_value or "").strip()
    plain = raw
    if plain.startswith("**") and plain.count("**") >= 2:
        inner, tail = plain[2:].split("**", 1)
        plain = inner + tail
    m = _AUTH_RE.match(plain)
    auth_word = m.group(1) if m else ""
    level_map = {
        "公开": "public",
        "登录": "login",
        "管理员": "admin",
        "管理员及以上": "admin",
        "超管": "super",
        "仅超管": "super",
        "密钥鉴权": "key",
    }
    level = level_map.get(auth_word, "unknown")
    detail = plain[m.end():].strip() if m else plain
    detail = re.sub(r"^\+\s*", "", detail)
    return {
        "level": level,
        "label": "密钥" if auth_word == "密钥鉴权" else (auth_word or "鉴权"),
        "detail_html": _render(detail) if detail else "",
    }


def _parse_fields(chunk_lines):
    """把接口条目下的 `- 标签：值` 列表解析为字段数组 + 页脚说明。

    返回 `(fields, footer_md)`：
      - `fields`: `[{label, kind, html, raw}]`；
      - `footer_md`: 字段之后的自由段落（如「该模块源码位置」），单独展示为脚注。
    """
    fields = []
    footer = []
    in_footer = False
    cur = None  # {label, first, cont: []}

    def _flush():
        nonlocal cur
        if not cur:
            return
        value_md = _normalize_field_value(cur["first"], cur["cont"])
        label = _clean_label(cur["label"])
        kind = {
            "说明": "desc", "请求": "request", "成功": "success", "失败": "fail",
        }.get(label, "other")
        fields.append({
            "label": label,
            "kind": kind,
            "html": _render(value_md),
            "_value_md": value_md,
        })
        cur = None

    for raw in chunk_lines:
        line = raw.rstrip()
        if line.strip():
            is_top_bullet = line.startswith("- ")
            if is_top_bullet:
                m = _FIELD_RE.match(line)
                if m:
                    _flush()
                    if in_footer:
                        footer.append(line)
                        continue
                    cur = {"label": m.group(1), "first": m.group(2), "cont": []}
                    continue
                # 顶层 bullet 但不匹配「标签：值」：视作当前字段的续行（或页脚）
                if in_footer or not cur:
                    in_footer = True
                    footer.append(line)
                    continue
                cur["cont"].append(line)
                continue

            # 无缩进、非空、非 bullet 的行：退出字段区，进入页脚说明
            if not line.startswith((" ", "\t")) and cur is not None:
                _flush()
                in_footer = True
            if in_footer:
                footer.append(line)
            elif cur is not None:
                cur["cont"].append(line)
            else:
                footer.append(line)
        else:
            if in_footer:
                footer.append("")
            elif cur is not None:
                cur["cont"].append("")
    _flush()
    while footer and not footer[-1].strip():
        footer.pop()
    footer_md = "\n".join(footer).strip()
    footer_md = re.sub(r"^\s*---+\s*\n?", "", footer_md)
    footer_md = _strip_trailing_rule(footer_md)
    if _BOLD_LABEL_RE.match(footer_md):
        footer_md = ""
    return fields, footer_md


def _parse_endpoint(head_line, chunk_lines):
    m = _ENTRY_RE.match(head_line.strip())
    if not m:
        return None
    methods = [x.strip() for x in m.group(1).split(",") if x.strip()]
    path = m.group(2).strip()
    title = m.group(3).strip()
    fields, footer_md = _parse_fields(chunk_lines)

    auth = {"level": "unknown", "label": "未标注", "detail_html": ""}
    kept = []
    for f in fields:
        if f["label"] == "鉴权":
            auth = _parse_auth(f.get("_value_md", ""))
            continue
        f.pop("_value_md", None)
        kept.append(f)

    return {
        "id": endpoint_id(methods, path),
        "methods": methods,
        "path": path,
        "title": title,
        "auth": auth,
        "fields": kept,
        "footer_html": _render(footer_md) if footer_md else "",
        "auto": False,
    }


def _split_h3_chunks(section_body):
    """按 `### ` 切块，返回 `[(heading_line, body_lines)]` 与块前导内容。"""
    lines = section_body.splitlines()
    preamble = []
    chunks = []
    cur_head = None
    cur_body = None
    for line in lines:
        if line.startswith("### "):
            if cur_head is not None:
                chunks.append((cur_head, cur_body))
            cur_head = line[4:].strip()
            cur_body = []
        elif cur_head is None:
            preamble.append(line)
        else:
            cur_body.append(line)
    if cur_head is not None:
        chunks.append((cur_head, cur_body))
    return "\n".join(preamble), chunks


def _parse_guides_and_modules(markdown_text):
    """解析 API.md 正文。返回 (meta, guides, modules)。"""
    title = ""
    meta = {"doc_version": "", "updated_at": "", "note": ""}
    first_h2 = None
    lines = markdown_text.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("# ") and not title:
            title = line[2:].strip()
        if line.startswith("## "):
            first_h2 = i
            break
    preamble = "\n".join(lines[:first_h2]) if first_h2 is not None else markdown_text
    m = _META_RE.search(preamble)
    if m:
        meta["doc_version"] = m.group(1)
        tail = (m.group(2) or "").strip()
        tail = tail.strip("（）()").strip()
        dm = re.match(r"^(\d{4}-\d{2}-\d{2})\s*同步[：:]?\s*(.*)$", tail)
        if dm:
            meta["updated_at"] = dm.group(1)
            meta["note"] = dm.group(2).strip()
        else:
            meta["note"] = tail

    body = "\n".join(lines[first_h2:]) if first_h2 is not None else ""
    parts = _SECTION_SPLIT_RE.split(body)
    # re.split 带捕获组 → [前导, 标题1, 正文1, 标题2, 正文2, ...]
    raw_sections = []
    for i in range(1, len(parts) - 1, 2):
        raw_sections.append((parts[i].strip(), parts[i + 1]))

    guides = []
    modules = []
    seen_ids = set()
    guide_seq = 0

    for sec_title, sec_body in raw_sections:
        if sec_title == "目录":
            continue
        tm = _MODULE_TITLE_RE.match(sec_title)
        if not tm:
            guide_seq += 1
            gid = GUIDE_IDS.get(sec_title, "guide-%d" % guide_seq)
            while gid in seen_ids:
                gid += "-x"
            seen_ids.add(gid)
            guides.append({
                "id": gid,
                "kind": "guide",
                "title": sec_title,
                "html": _render(_strip_trailing_rule(sec_body)),
            })
            continue

        mod_title, tag = tm.group(1).strip(), tm.group(2).strip()
        mod_id = tag.replace("/", "-")
        preamble_md, chunks = _split_h3_chunks(sec_body)
        endpoints = []
        extra_chunks = [preamble_md.strip()] if preamble_md.strip() else []
        for head, chunk_body in chunks:
            ep = _parse_endpoint(head, chunk_body)
            if ep is not None:
                endpoints.append(ep)
            else:
                # 非接口小节（例如「分块上传四件套」说明）：保留到模块概览
                extra_chunks.append("### " + head.strip() + "\n" + "\n".join(chunk_body))
        overview_md = "\n\n".join(x for x in extra_chunks if x).strip()
        overview_md = _strip_bold_group_labels(_strip_trailing_rule(overview_md))
        modules.append({
            "id": mod_id,
            "kind": "module",
            "title": mod_title,
            "tag": "/" + tag,
            "overview_html": _render(overview_md) if overview_md else "",
            "count": len(endpoints),
            "endpoints": endpoints,
        })
        seen_ids.add(mod_id)

    # 指南按阅读顺序排列（未在 GUIDE_ORDER 里的追加在末尾）
    order = {gid: i for i, gid in enumerate(GUIDE_ORDER)}
    guides.sort(key=lambda g: order.get(g["id"], 999))
    meta["title"] = title
    return meta, guides, modules


def _auto_endpoint_from_route(method, path, doc):
    doc = (doc or "").strip()
    first_line = doc.splitlines()[0].strip() if doc else ""
    summary = first_line or path
    desc = doc or "该接口已在运行时注册，尚未在 API.md 中补充说明。"
    return {
        "id": endpoint_id([method], path),
        "methods": [method],
        "path": path,
        "title": summary,
        "auth": {"level": "unknown", "label": "未标注", "detail_html": ""},
        "fields": [{"label": "说明", "kind": "desc", "html": _render(desc)}],
        "footer_html": "",
        "auto": True,
    }


def _module_for_path(modules, path):
    """按最长路径前缀把运行时新路由归入已有模块；找不到则返回 None。"""
    if path.startswith("/admin/"):
        for mod in modules:
            if mod["tag"] == "/admin":
                return mod
        return None
    best = None
    best_len = -1
    for mod in modules:
        prefix = "/api" + mod["tag"]  # /api + /auth → /api/auth
        if path == prefix or path.startswith(prefix + "/"):
            if len(prefix) > best_len:
                best, best_len = mod, len(prefix)
    return best


def collect_live_routes(app):
    """从 Flask `url_map` 收集当前进程真实存在的接口（/api/* 与后台 JSON 接口）。

    返回去重并排序的 `[{method, path, doc}]`；`doc` 取视图函数 docstring，
    供「运行时新增接口」自动收录时作为临时说明。
    """
    out = {}
    for rule in app.url_map.iter_rules():
        path = str(rule.rule)
        methods = sorted((rule.methods or set()) - {"HEAD", "OPTIONS"})
        if not methods:
            continue
        view = app.view_functions.get(rule.endpoint)
        func_name = getattr(view, "__name__", "") if view else ""
        is_admin_json = path.startswith("/admin/") and func_name in ADMIN_JSON_FUNCS
        if not (path.startswith("/api/") or is_admin_json):
            continue
        doc = (getattr(view, "__doc__", "") or "").strip() if view else ""
        for method in methods:
            out[(method, path)] = {
                "method": method,
                "path": path,
                "doc": doc,
            }
    return [out[k] for k in sorted(out)]


def merge_live_routes(modules, live_routes):
    """把运行时存在、文档尚未收录的接口补进模块目录；返回新增条数。

    `live_routes`: `[{method, path, doc}]`（通常来自 `app.url_map`）。
    只在文档里没有同 (method, path) 条目时新增，绝不删除文档已有条目 ——
    已废弃条目由 CI 的同步守卫（`test_api_doc_sync.py`）拦截，运行时不擅自吞内容。
    """
    documented = set()
    for mod in modules:
        for ep in mod["endpoints"]:
            for meth in ep["methods"]:
                documented.add((meth.upper(), ep["path"]))
    added = 0
    for route in live_routes or []:
        method = (route.get("method") or "").upper()
        path = route.get("path") or ""
        if not method or not path or (method, path) in documented:
            continue
        target = _module_for_path(modules, path)
        if target is None:
            target = next((m for m in modules if m["id"] == "auto"), None)
            if target is None:
                target = {
                    "id": "auto", "kind": "module", "title": "运行时新增接口",
                    "tag": "", "overview_html": "", "count": 0, "endpoints": [],
                }
                modules.append(target)
        ep = _auto_endpoint_from_route(method, path, route.get("doc"))
        target["endpoints"].append(ep)
        target["count"] = len(target["endpoints"])
        documented.add((method, path))
        added += 1
    return added


def build_docs_spec(markdown_text, live_routes=None):
    """把 API.md 文本 + 运行时路由清单构建成结构化文档对象。"""
    meta, guides, modules = _parse_guides_and_modules(markdown_text or "")
    auto_added = merge_live_routes(modules, live_routes)
    documented_count = sum(len(m["endpoints"]) for m in modules) - auto_added
    endpoint_count = sum(len(m["endpoints"]) for m in modules)
    return {
        "available": True,
        "title": "API 文档",
        "doc_version": meta.get("doc_version", ""),
        "updated_at": meta.get("updated_at", ""),
        "note": meta.get("note", ""),
        "guides": guides,
        "modules": modules,
        "counts": {
            "endpoints": endpoint_count,
            "documented": documented_count,
            "auto_added": auto_added,
            "modules": len(modules),
            "guides": len(guides),
        },
    }
