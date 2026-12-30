# -*- coding: utf-8 -*-
"""v7.9.0 footer_html 白名单清洗（bleach）守卫。

产品口径不变：自定义页脚代码仍支持贴统计脚本（`<script>` 内联 / 外链都保留），
但保存、`/api/site` 出口、SSR 页脚三处都过同一套 bleach 白名单：
- 剥离 `on*` 事件属性、`javascript:` 链接、白名单外标签（object/embed/form…）、
  含 `url()` / `expression()` / `@import` 的内联样式与 `<style>` 块；
- `<script>` 块**整体原样保留**（不能被 bleach 转义 `<` / `&`，否则 `a && b` 直接语法错误）；
- 空白与缩进不折叠（站主贴的代码排版有意义）。
"""
import contextlib
import os
import secrets

import pytest

from models import Setting, User, ROLE_SUPER, db
from utils import sanitize_footer_html

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PASSWORD = "Passw0rd!23"

SAMPLE = '<script>console.log("footer-ok")</script><p>本站由我维护 · <a href="/about">关于</a></p>'
NASTY = (
    '<p onclick="alert(1)" style="color:red">ok</p>'
    '<a href="javascript:alert(1)">bad</a>'
    '<img src=x onerror=alert(1)>'
    '<object data="x">obj</object>'
    '<div style="background:url(http://evil/x)">y</div>'
    '<style>@import url(//evil/x.css);</style>'
    '<style>.keep{color:red}</style>'
)


def _r():
    return secrets.token_hex(4)


@pytest.fixture(autouse=True)
def _clear_rate_limit():
    with contextlib.suppress(Exception):
        from utils.net import _RATE
        _RATE.clear()
    yield
    with contextlib.suppress(Exception):
        from utils.net import _RATE
        _RATE.clear()


@pytest.fixture(autouse=True)
def _no_cert_recheck(monkeypatch):
    from admin import settings as admin_settings
    monkeypatch.setattr(admin_settings, "_trigger_cert_recheck", lambda: None)


@pytest.fixture(autouse=True)
def _restore_footer(app):
    with app.app_context():
        old = Setting.query.filter_by(key="footer_html").first()
        old_val = old.value if old else None
    yield
    with app.app_context():
        row = Setting.query.filter_by(key="footer_html").first()
        if old_val is None:
            if row:
                db.session.delete(row)
        elif row:
            row.value = old_val
        else:
            db.session.add(Setting(key="footer_html", value=old_val))
        db.session.commit()


def _csrf(client):
    d = client.get("/api/csrf").get_json() or {}
    return d.get("csrf_token") or d.get("token") or ""


def _super_client(app, client):
    uname = "fs_%s" % _r()
    with app.app_context():
        u = User(username=uname, email=uname + "@example.com", role=ROLE_SUPER,
                 must_change_password=False)
        u.set_password(PASSWORD)
        db.session.add(u)
        db.session.commit()
    r = client.post("/api/auth/login", json={"username": uname, "password": PASSWORD},
                    headers={"X-CSRF-Token": _csrf(client)})
    assert r.status_code == 200
    return client, uname


# ---------- 纯函数 ----------

def test_script_kept_verbatim_and_normal_html_untouched():
    assert sanitize_footer_html(SAMPLE) == SAMPLE
    # 脚本里的 < / && 不能被转义（否则统计脚本语法错误、静默失效）
    js = "<script>if (a < b && c > d) { console.log('</div>') }</script>"
    assert sanitize_footer_html(js) == js
    # 空白与缩进保留
    ws = "  <p>a</p>\n\n<b>b</b>  "
    assert sanitize_footer_html(ws) == ws


def test_dangerous_markup_stripped():
    out = sanitize_footer_html(NASTY)
    assert "onclick" not in out and "onerror" not in out
    assert "javascript:" not in out
    assert "<object" not in out
    assert "url(" not in out and "@import" not in out
    assert "expression" not in out
    # 正常部分保留
    assert "<p style=\"color:red\">ok</p>" in out
    assert "<style>.keep{color:red}</style>" in out


def test_empty_and_none():
    assert sanitize_footer_html("") == ""
    assert sanitize_footer_html(None) == ""


def test_script_with_src_and_inline_kept():
    s = ('<script async src="https://stats.example.com/a.js"></script>'
         '<script>var x = 1 && 2;</script>')
    assert sanitize_footer_html(s) == s


# ---------- 写入侧 ----------

def test_admin_save_sanitizes_footer_html(app, client):
    c, _ = _super_client(app, client)
    payload = {"site_title": "T", "site_name": "N", "site_url": "https://www.example.com",
               "footer_html": NASTY}
    r = c.post("/admin/settings", data=payload, headers={"X-CSRF-Token": _csrf(c)},
               follow_redirects=True)
    assert r.status_code == 200
    with app.app_context():
        saved = Setting.query.filter_by(key="footer_html").first().value
    assert "onclick" not in saved and "javascript:" not in saved and "<object" not in saved
    assert "<p style=\"color:red\">ok</p>" in saved
    assert "白名单清洗" in r.get_data(as_text=True), "清洗发生了要明确告诉站主"


# ---------- 出口侧：/api/site 与 SSR ----------

def test_api_site_sanitizes_dirty_stored_value(app, client):
    with app.app_context():
        row = Setting.query.filter_by(key="footer_html").first()
        if not row:
            row = Setting(key="footer_html", value="")
            db.session.add(row)
        row.value = NASTY
        db.session.commit()
    d = client.get("/api/site").get_json()
    assert "onclick" not in d["footer_html"] and "javascript:" not in d["footer_html"]
    assert "<p style=\"color:red\">ok</p>" in d["footer_html"]


def test_ssr_page_sanitizes_dirty_stored_value_and_keeps_script_nonce(app, client):
    with app.app_context():
        row = Setting.query.filter_by(key="footer_html").first()
        if not row:
            row = Setting(key="footer_html", value="")
            db.session.add(row)
        row.value = '<p onclick="alert(1)">x</p>' + SAMPLE
        db.session.commit()
    html = client.get("/login").get_data(as_text=True)
    assert "<footer" in html
    assert "onclick" not in html, "SSR 页脚出口没清洗脏值"
    assert 'console.log("footer-ok")' in html
    assert '<script nonce="' in html, "清洗后内联脚本仍应拿到 nonce"


def test_settings_hint_mentions_whitelist(app, client):
    c, _ = _super_client(app, client)
    html = c.get("/admin/settings").get_data(as_text=True)
    assert "白名单清洗" in html
