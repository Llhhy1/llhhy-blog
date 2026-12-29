# -*- coding: utf-8 -*-
"""文档页结构化数据接口守卫（`GET /api/docs`）。

把「文档页比代码慢一拍」钉死在三个层面：

1. **解析完整**：每个真实接口都进了结构化目录，字段 / 鉴权 / 方法 / 路径齐全，
   页面 id 唯一且 URL 安全（可写进 `?p=` 深链）；
2. **实时跟随**：运行时已有、API.md 尚未收录的接口会自动补进目录（`auto: true`），
   并按最长路径前缀归入对应模块；
3. **内容同源**：接口返回的所有 HTML 都来自 `utils.render_markdown` 清洗后的
   文档正文；文档文件变化后缓存自动失效，响应里的版本号取运行时 APP_VERSION。
"""
import io
import os
import re

from docs_spec import (
    ADMIN_JSON_FUNCS,
    build_docs_spec,
    collect_live_routes,
    endpoint_id,
)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API_MD = os.path.join(ROOT, "myblog", "API.md")

_AUTH_LEVELS = {"public", "login", "admin", "super", "key", "unknown"}
_ID_RE = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def _doc_text():
    with io.open(API_MD, encoding="utf-8") as f:
        return f.read()


def _all_pages(spec):
    for g in spec["guides"]:
        yield g
    for m in spec["modules"]:
        yield m
        yield from m["endpoints"]


def test_结构化输出覆盖全部接口且字段齐全(app):
    spec = build_docs_spec(_doc_text(), collect_live_routes(app))
    assert spec["available"] is True
    assert spec["guides"] and spec["modules"]
    assert spec["counts"]["endpoints"] == sum(len(m["endpoints"]) for m in spec["modules"])
    assert spec["counts"]["documented"] == spec["counts"]["endpoints"] - spec["counts"]["auto_added"]
    # v7.5.0 删除微动态 7 条接口后 196 → 188（另 1 条 auto 随之消失；此数只作「解析没丢条目」的下限）
    assert spec["counts"]["endpoints"] >= 188, "API.md 的接口条目不应在解析中丢失"

    ids = []
    for m in spec["modules"]:
        assert _ID_RE.match(m["id"]), "模块 id 不适合写进 URL：%r" % m["id"]
        ids.append(m["id"])
        assert m["overview_html"] is not None
        for ep in m["endpoints"]:
            ids.append(ep["id"])
            assert _ID_RE.match(ep["id"]), "接口 id 不适合写进 URL：%r" % ep["id"]
            assert ep["methods"] and all(re.fullmatch(r"[A-Z]+", x) for x in ep["methods"])
            assert ep["path"].startswith(("/api/", "/admin/")), ep["path"]
            assert ep["title"].strip()
            assert ep["auth"]["level"] in _AUTH_LEVELS
            assert ep["fields"], "接口没有字段：%s %s" % (ep["methods"], ep["path"])
            for f in ep["fields"]:
                assert f["label"] and f["html"], "字段渲染为空：%s %s" % (ep["path"], f["label"])
                assert "raw" not in f and "_value_md" not in f, "内部解析字段泄漏进响应"
    for g in spec["guides"]:
        assert _ID_RE.match(g["id"]), g["id"]
        assert g["html"].strip()
        ids.append(g["id"])
    assert len(ids) == len(set(ids)), "页面 id 冲突（深链会指错页）"


def test_页面id生成规则稳定且保留扩展槽():
    assert endpoint_id(["GET"], "/api/auth/me") == "get-api-auth-me"
    assert endpoint_id(["POST", "PUT"], "/api/mobile/post/<int:post_id>") == "post-put-api-mobile-post-int-post-id"
    assert endpoint_id(["GET"], "/api/og/page/list") == "get-api-og-page-list"


def test_表格与嵌套列表在字段内正确渲染():
    """移动端 / SSE 等接口的字段包含表格和缩进列表，不能退化成一段文字。"""
    spec = build_docs_spec(_doc_text(), [])
    sse = next(
        ep for m in spec["modules"] for ep in m["endpoints"]
        if ep["path"] == "/api/realtime/stream"
    )
    event_field = next(f for f in sse["fields"] if f["label"] == "事件")
    assert "<table>" in event_field["html"], "SSE 事件表没有渲染成 <table>"
    assert "<thead>" in event_field["html"] and "<tbody>" in event_field["html"]
    notice = next(f for f in sse["fields"] if f["label"] == "注意")
    assert "<ul>" in notice["html"] and "<li>" in notice["html"]
    # 「该模块源码位置」应进 footed 补充信息，而不是挂在最后一个字段里
    assert "该模块源码位置" in sse["footer_html"]
    for f in sse["fields"]:
        assert "该模块源码位置" not in f["html"]


def test_移动端分组标签不会污染接口页脚与模块概览():
    spec = build_docs_spec(_doc_text(), [])
    for m in spec["modules"]:
        for ep in m["endpoints"]:
            footer = re.sub(r"<[^>]+>", "", ep.get("footer_html") or "").strip()
            if footer:
                assert "源码位置" in footer, "接口页脚混入分组标签：%s -> %r" % (ep["path"], footer)
    mobile = next(m for m in spec["modules"] if m["id"] == "mobile")
    plain = re.sub(r"<[^>]+>", "", mobile["overview_html"])
    assert "本组通用约定" in plain
    assert "概览" not in plain[:40], "纯标签段落不应留在模块导语顶部"


def test_运行时存在但未入文档的接口自动收录():
    doc = """# 演示 API 文档

> 版本：**v9.9.9**（2026-01-02 同步：演示）

## 通用约定

先读约定。

## 分组一 /og

分组说明。

### `GET /api/og/a` — 已有接口

- 鉴权：公开
- 说明：文档已收录
- 请求：无
- 成功：`200 {"ok": true}`

## 列表页壳页 /og/page

壳页说明。

### `GET /api/og/page/a` — 已有壳页接口

- 鉴权：公开
- 说明：壳页接口
- 请求：无
- 成功：`200 {"ok": true}`
"""
    live = [
        {"method": "GET", "path": "/api/og/a", "doc": "已有接口"},
        {"method": "GET", "path": "/api/og/page/a", "doc": "已有壳页接口"},
        {"method": "GET", "path": "/api/og/page/new-one", "doc": "新增的壳页接口"},
        {"method": "POST", "path": "/api/og/a", "doc": "同路径不同方法"},
        {"method": "GET", "path": "/api/unlisted/thing", "doc": "完全未分类的接口"},
    ]
    spec = build_docs_spec(doc, live)
    assert spec["counts"]["documented"] == 2
    assert spec["counts"]["auto_added"] == 3, "只应补进文档没有的 3 条"

    og = next(m for m in spec["modules"] if m["id"] == "og")
    assert any(e["path"] == "/api/og/a" and e["methods"] == ["POST"] and e["auto"] for e in og["endpoints"])

    # 最长前缀优先：/api/og/page/* 归到 og-page，而不是 og
    og_page = next(m for m in spec["modules"] if m["id"] == "og-page")
    assert any(e["path"] == "/api/og/page/new-one" and e["title"] == "新增的壳页接口" and e["auto"] for e in og_page["endpoints"])
    assert not any(e["path"] == "/api/og/page/new-one" for e in og["endpoints"])

    auto_mod = next(m for m in spec["modules"] if m["id"] == "auto")
    assert auto_mod["title"] == "运行时新增接口"
    assert auto_mod["endpoints"][0]["path"] == "/api/unlisted/thing"
    assert auto_mod["endpoints"][0]["auto"] is True
    assert "完全未分类的接口" in auto_mod["endpoints"][0]["fields"][0]["html"]

    # 再跑一遍（同一份 live 输入）结果稳定，不会重复追加
    again = build_docs_spec(doc, live)
    assert again["counts"] == spec["counts"]


def test_后台JSON接口清单与同步测试一致():
    """docs_spec.ADMIN_JSON_FUNCS 与 test_api_doc_sync 的口径必须一致。"""
    import test_api_doc_sync as sync_test
    assert ADMIN_JSON_FUNCS == sync_test._ADMIN_JSON_FUNCS, (
        "docs_spec.ADMIN_JSON_FUNCS 与 test_api_doc_sync._ADMIN_JSON_FUNCS 漂移"
    )


def test_接口返回结构化载荷与运行时版本(app, client):
    import config

    r = client.get("/api/docs")
    assert r.status_code == 200
    ct = r.headers.get("Content-Type", "")
    assert "application/json" in ct
    data = r.get_json()
    assert data["available"] is True
    assert data["version"] == config.APP_VERSION
    assert data["doc_version"] == config.APP_VERSION
    assert data["updated_at"]
    assert data["counts"]["guides"] == len(data["guides"])
    assert data["counts"]["modules"] == len(data["modules"])
    assert data["counts"]["endpoints"] == sum(len(m["endpoints"]) for m in data["modules"])

    # 真实路由全部出现在目录里（运行时不会比代码少接口）
    live = collect_live_routes(app)
    api_pairs = {(meth, e["path"]) for m in data["modules"] for e in m["endpoints"] for meth in e["methods"]}
    missing = [(r["method"], r["path"]) for r in live if (r["method"], r["path"]) not in api_pairs]
    assert not missing, "运行时路由未出现在 /api/docs：%s" % missing[:10]
    assert data["counts"]["auto_added"] == 0, "仓库内 API.md 应已覆盖当前全部路由"

    # 第二次命中缓存，结构与内容一致
    data2 = client.get("/api/docs").get_json()
    assert data2["counts"] == data["counts"]


def test_文档文件变化后接口实时更新(app, client, monkeypatch, tmp_path):
    """改 API.md 后无需重启/清缓存，下一次请求就返回新内容。"""
    import api.system as system

    doc_v1 = """# 演示文档

> 版本：**v9.9.9**（2026-01-02 同步：v1）

## 快速开始

第一版说明。
"""
    doc_v2 = doc_v1.replace("第一版说明", "第二版说明")

    f = tmp_path / "API.md"
    f.write_text(doc_v1, encoding="utf-8")
    monkeypatch.setattr(system, "_api_doc_path", lambda: str(f))
    monkeypatch.setattr(system, "_API_DOC_CACHE", {"key": None, "spec": None})

    d1 = client.get("/api/docs").get_json()
    assert d1["guides"][0]["title"] == "快速开始"
    assert "第一版说明" in d1["guides"][0]["html"]

    f.write_text(doc_v2, encoding="utf-8")
    st = f.stat()
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 1_000_000_000))
    d2 = client.get("/api/docs").get_json()
    assert "第二版说明" in d2["guides"][0]["html"], "改了 API.md 但缓存没有失效"


def test_文档缺失时返回可用标记而不是500(app, client, monkeypatch, tmp_path):
    import api.system as system

    monkeypatch.setattr(system, "_api_doc_path", lambda: str(tmp_path / "missing.md"))
    monkeypatch.setattr(system, "_API_DOC_CACHE", {"key": None, "spec": None})
    r = client.get("/api/docs")
    assert r.status_code == 200
    d = r.get_json()
    assert d["available"] is False
    assert d["modules"] == [] and d["guides"] == []
    assert d["reason"] == "文档文件不可用"


def test_文档页前端消费结构化数据与深链():
    """静态契约：前端必须从 /api/docs 的结构化字段渲染，而不是退回整篇 HTML。"""
    vue = os.path.join(ROOT, "vue-frontend", "src", "views", "DocsView.vue")
    with io.open(vue, encoding="utf-8") as f:
        src = f.read()
    for needle in (
        'fetch("/api/docs"',
        "data.modules",
        "data.guides",
        "route.query.p",
        "router.replace({ query",
        "endpointFields",
        "currentPage.mod.endpoints",
        "decorateCodeBlocks",
        "function decorateCodeBlocks",
        "decorateCodeBlocks()",
        "openModules",
        "is-drawer-open",
        "revealActiveNav",
    ):
        assert needle in src, "DocsView.vue 缺少约定实现：%s" % needle
    assert "v-html=\"fullHtml\"" not in src, "不应再整篇注入后端大 HTML"
