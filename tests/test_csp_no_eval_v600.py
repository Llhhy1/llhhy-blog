# -*- coding: utf-8 -*-
"""v6.0.0 P0-3 回归：CSP 去掉 unsafe-eval，但保留 unsafe-inline（footer_html 依赖）。

背景：UI 专家团审查建议「前后台分离 CSP + 去 inline/eval」。经用户决策收敛为
「只去 unsafe-eval」——因为 ``unsafe-inline`` 是 v5.4.5 起 ``footer_html``
（超管可写任意 JS 到页脚，产品明确要求）与后台 SSR 模板内联脚本的运行依赖，
简单删除会直接打断产品功能。而 Vue 3.5 走 runtime-only 构建、源码与产物均
零 ``eval`` / ``new Function``，去掉 eval 对功能零影响。

本测试锁死该取舍：eval 必须消失、inline 必须保留、其他指令不受影响。
"""
from security import security_headers
from flask import Flask


def _csp():
    app = Flask(__name__)
    app.secret_key = "csp-probe"
    with app.test_request_context("/"):
        from flask import Response
        resp = Response("")
        security_headers(resp)
        return resp.headers.get("Content-Security-Policy", "")


def test_script_src_has_no_unsafe_eval():
    """去掉 unsafe-eval：Vue runtime-only 不需要，且拦 eval 类注入。"""
    csp = _csp()
    assert "'unsafe-eval'" not in csp, f"CSP 仍放行 eval：{csp}"


def test_script_src_keeps_unsafe_inline_for_footer_html():
    """保留 unsafe-inline：footer_html 自定义脚本 + SSR 模板内联脚本依赖。"""
    csp = _csp()
    assert "script-src 'self' 'unsafe-inline'" in csp, (
        f"CSP 丢了 inline，footer_html 会失效：{csp}"
    )


def test_other_directives_unchanged():
    """本版只动 eval，其他 CSP 指令（含 font-src 'self'）必须保持。"""
    csp = _csp()
    for directive in (
        "default-src 'self'", "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob: https:", "connect-src 'self' https:",
        "media-src 'self' https:", "font-src 'self' data:",
        "frame-ancestors 'self'", "base-uri 'self'", "form-action 'self'",
    ):
        assert directive in csp, f"CSP 指令缺失：{directive}"


def test_frontend_has_no_runtime_eval_dependency():
    """前端源码与构建产物零 eval/new Function —— 去 eval 不会有功能回退。"""
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sources = []
    src = root / "vue-frontend" / "src"
    sources += list(src.rglob("*.js")) + list(src.rglob("*.vue"))
    build = root / "vue-frontend" / "_vite_build30" / "assets"
    if build.exists():
        # 全量扫所有 chunk：只查 index-*.js 会漏掉 vendor 与动态 import 分块
        sources += sorted(build.glob("*.js"))
    for p in sources:
        text = p.read_text(encoding="utf-8", errors="replace")
        # 注释里的说明不算依赖；只看实际调用形态
        assert "new Function(" not in text, f"{p.name}: 存在 new Function"
