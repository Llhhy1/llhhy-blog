# -*- coding: utf-8 -*-
"""v7.7.2 后台回归补漏 + CSP 观察期开关守卫。

背景：v7.7.1 上线后做后台真浏览器回归（11 个后台页 × 1440/390 × 亮/暗），发现
① 去框线段只覆盖 `.card/.stat-card/.panel` 等，`.section-box/.hero-card/.notify-card/
   .filter-form/.admin-table` 与主题中心 `.tc-*` 容器仍是 1px 描边；
② 手机端 `.admin-table tr` 卡片描边写在 base.html 内联样式（晚于 admin.css）→ 仍描边；
③ 站点设置页 slug 预览 JS 请求 `/api/slug-preview`（实际路由是 `/admin/api/slug-preview`）→ 404。
另落地 S-2 前置：`CSP_REPORT_ONLY=true` 时追加 Report-Only 头（仅报告不拦截）。
"""
import pathlib
import re

from flask import Flask, Response

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_后台去框线覆盖仪表盘与主题中心容器():
    css = _read("myblog/static/admin.css")
    seg = css[css.index("v7.7.1 补充"):css.index("v7.7.0 ADMIN DE-FRAME END")]
    for sel in (".section-box", ".hero-card", ".notify-card", ".filter-form", ".admin-table",
                ".hint-block", ".admin-main .tc-adv", ".admin-main .tc-ws", ".admin-main .tc-market"):
        assert sel in seg, "去框线补充段缺选择器 %s" % sel
    assert "border-color: var(--edge-card)" in seg
    admin_seg = css[css.index("v7.7.0 后台去框线"):css.index("v7.7.0 ADMIN DE-FRAME END")]
    assert "@media" not in admin_seg and "!important" not in admin_seg


def test_手机端后台表格卡片化不再描边():
    s = _read("myblog/templates/admin/base.html")
    assert "border: 1px solid var(--edge-card, transparent)" in s
    assert "box-shadow: var(--shadow-card," in s
    # 原先写死的 --border 描边不应再出现在手机端 tr 规则里
    assert re.search(r"\.admin-table tr \{[^}]*border: 1px solid var\(--border", s) is None


def test_站点设置slug预览请求正确路由():
    # v7.8.0 起脚本迁到 static/admin-settings.js，模板只引用外部文件
    js = _read("myblog/static/admin-settings.js")
    assert "'/admin/api/slug-preview?title='" in js
    assert "open('GET', '/api/slug-preview" not in js
    assert "admin-settings.js" in _read("myblog/templates/admin/settings.html")


def _headers_with(config):
    app = Flask(__name__)
    app.secret_key = "csp-ro-probe"
    app.config.update(config)
    with app.test_request_context("/"):
        resp = Response("")
        from security import security_headers
        security_headers(resp)
        return resp.headers


def test_默认不下发report_only头():
    h = _headers_with({})
    assert "Content-Security-Policy" in h
    assert "Content-Security-Policy-Report-Only" not in h


def test_开启后观察策略收紧script_src且强制策略不变():
    h = _headers_with({"CSP_REPORT_ONLY": True})
    enforce = h.get("Content-Security-Policy", "")
    ro = h.get("Content-Security-Policy-Report-Only", "")
    # v7.8.0 起强制策略已是 self+nonce（无 unsafe-inline）；观察策略保持无 nonce 的 self
    assert "script-src 'self' 'nonce-" in enforce and "unsafe-inline" not in enforce.split("style-src")[0]
    assert "script-src 'self';" in ro and "unsafe-inline" not in ro.split("style-src")[0], \
        "观察策略 script-src 必须只含 'self'：%s" % ro
    assert "style-src 'self' 'unsafe-inline'" in ro
    assert "report-uri" not in ro


def test_可配置report_uri():
    h = _headers_with({"CSP_REPORT_ONLY": True, "CSP_REPORT_URI": "https://example.test/csp"})
    ro = h.get("Content-Security-Policy-Report-Only", "")
    assert ro.endswith("report-uri https://example.test/csp")


def test_后台观感层描边被末尾覆盖收口():
    css = _read("myblog/static/admin.css")
    seg = css[css.index("v7.7.2：v5.0+ 观感层"):css.index("v7.7.0 ADMIN DE-FRAME END")]
    for sel in (".admin-main table", ".admin-main .stat-card", ".admin-main .media-card",
                ".admin-main .auth-box", ".admin-main .settings-section", ".admin-main .bk-ov-card",
                ".admin-main .tc-import", ".admin-main details.panel", ".admin-main fieldset",
                ".admin-main .bulk-bar", ".admin-main input[type=text]"):
        assert sel in seg, "收口段缺选择器 %s" % sel
    assert "border-color: var(--edge-card)" in seg
    assert "border-color: var(--edge-field)" in seg and "background: var(--surface-2)" in seg
    assert "border-color: var(--edge-field-on)" in seg
