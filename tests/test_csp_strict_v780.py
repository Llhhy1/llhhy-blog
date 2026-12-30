# -*- coding: utf-8 -*-
"""v7.8.0（S-2 落地）：严格 CSP —— script-src 去 unsafe-inline，改 'self' + 每请求 nonce。

守卫清单：
1. 全部模板（后台 + 公开 SSR）不得再有内联可执行 <script> 与内联 on* 处理器；
   只允许 `<script type="application/json">` 数据块（非执行脚本，CSP 不管）。
2. 强制 CSP：script-src = 'self' 'nonce-…'（无 unsafe-inline / 无 unsafe-eval）；
   style-src 仍保留 unsafe-inline（内联 style 属性依赖）。
3. nonce 每请求随机且同一响应内模板与头一致；footer_html 内联 <script> 由过滤器补 nonce。
4. 页面参数走 #page-data JSON 块，且数据块必须排在外链脚本之前（否则脚本执行时取不到）。
5. 后台内联事件处理器统一收口为 data-* 委托（admin-base.js）。
"""
import pathlib
import re

from flask import Flask, Response, g

ROOT = pathlib.Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "myblog" / "templates"
STATIC = ROOT / "myblog" / "static"


def _read(p):
    return p.read_text(encoding="utf-8")


def _headers(config=None):
    app = Flask(__name__)
    app.secret_key = "csp-strict-probe"
    app.config.update(config or {})
    with app.test_request_context("/"):
        resp = Response("")
        from security import security_headers
        security_headers(resp)
        return resp.headers


def _script_directive(csp):
    return [d.strip() for d in csp.split(";") if d.strip().startswith("script-src")][0]


def test_模板无内联可执行脚本与内联事件处理器():
    bad = []
    for p in sorted(TEMPLATES.rglob("*.html")):
        s = _read(p)
        for m in re.finditer(r"<script(?![^>]*\bsrc=)[^>]*>", s):
            tag = m.group(0)
            if 'type="application/json"' not in tag:
                bad.append("%s: 内联 script %s" % (p.name, tag[:60]))
        for m in re.finditer(r"\son(?:click|change|submit|input|keyup|keydown|load|error|focus|blur|"
                             r"mouseover|mouseout|toggle|dblclick|reset|select)\s*=", s):
            bad.append("%s: 内联事件处理器 %s" % (p.name, m.group(0).strip()))
    assert not bad, "仍有内联脚本/事件处理器：%s" % bad[:8]


def test_强制CSP为self加nonce且无unsafe_inline():
    h = _headers()
    csp = h.get("Content-Security-Policy", "")
    script = _script_directive(csp)
    assert script.startswith("script-src 'self' 'nonce-"), script
    assert "unsafe-inline" not in script and "unsafe-eval" not in script, script
    assert "style-src 'self' 'unsafe-inline'" in csp, "style-src 保留 unsafe-inline"
    for d in ("default-src 'self'", "img-src 'self' data: blob: https:",
              "connect-src 'self' https:", "frame-ancestors 'self'", "base-uri 'self'", "form-action 'self'"):
        assert d in csp, "缺指令 %s" % d


def test_nonce每响应随机():
    n1 = re.search(r"nonce-([A-Za-z0-9_-]+)", _headers().get("Content-Security-Policy", "")).group(1)
    n2 = re.search(r"nonce-([A-Za-z0-9_-]+)", _headers().get("Content-Security-Policy", "")).group(1)
    assert n1 != n2 and len(n1) >= 16


def test_footer_html内联脚本注入nonce_外链不动():
    from app import create_app
    app = create_app(enable_scheduler=False)
    with app.test_request_context("/"):
        g.csp_nonce = "TESTNONCE123"
        f = app.jinja_env.filters["csp_nonce_scripts"]
        html = ('<p>hi</p><script>console.log(1)</script>'
                '<script src="/static/x.js"></script>'
                '<script nonce="KEEP">x()</script>')
        out = f(html)
        assert '<script nonce="TESTNONCE123">console.log(1)</script>' in out
        assert '<script src="/static/x.js"></script>' in out, "外链脚本不应被改"
        assert '<script nonce="KEEP">x()</script>' in out, "已有 nonce 不应被覆盖"
        assert f("") == "" and f(None) is None


def test_页面数据块排在外链脚本之前():
    for name in ("theme_center", "edit_post", "album_edit", "media_lib", "seo", "ai_summary", "backup"):
        s = _read(TEMPLATES / "admin" / (name + ".html"))
        i_data = s.index('id="page-data"')
        m = re.search(r"<script src=\"\{\{ url_for\('static', filename='(admin-[a-z-]+\.js)'\)", s)
        assert m, "%s 未引用外链脚本" % name
        assert i_data < m.start(), "%s: page-data 必须在脚本之前（否则执行时取不到）" % name


def test_后台外链脚本文件都存在且基座含委托处理器():
    refs = set()
    for p in TEMPLATES.rglob("*.html"):
        refs.update(re.findall(r"filename='([a-z0-9\-]+\.js)'", _read(p)))
    for f in sorted(refs):
        assert (STATIC / f).is_file(), "模板引用的静态脚本不存在：%s" % f
    base = _read(STATIC / "admin-base.js")
    for tok in ("data-confirm", "data-autosubmit", "data-edit-row", "data-copy-target",
                "data-prompt-password", "#side-version-link", "window.__ADMIN__"):
        assert tok in base, "admin-base.js 缺收口处理器：%s" % tok
    boot = _read(STATIC / "boot-theme.js")
    assert "data-theme" in boot and "localStorage" in boot
    for t in ("admin/base.html", "admin/login.html", "admin/setup.html", "base.html"):
        assert "boot-theme.js" in _read(TEMPLATES / t), "%s 未引用 boot-theme.js" % t


def test_注册页验证码刷新改data属性委托():
    s = _read(TEMPLATES / "register.html")
    assert "data-captcha-refresh=" in s and "onclick=" not in s
    js = _read(STATIC / "script.js")
    assert "data-captcha-refresh" in js and "Date.now()" in js


def test_基座脚本在body末尾加载():
    s = _read(TEMPLATES / "admin" / "base.html")
    i = s.index("admin-base.js")
    assert i > s.index("{% block content %}"), "admin-base.js 必须在内容之后加载（否则拿不到 #update-banner）"
    assert i < s.index("</body>")
