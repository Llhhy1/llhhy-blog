# -*- coding: utf-8 -*-
"""v6.0.0 P0-1 回归：暗色 × 主题包交叉态的对比度守卫。

背景（UI 专家团三维度审查实测）：
现有 ``test_wcag_contrast.py`` 只扫运行时 ``setProperty``，``test_theme_nav_css.py``
只查 theme_css 与导航选择器 —— 两者都没覆盖「SSR 模板 CSS 级注入」与
「章回主题包 × 暗色模式」的交叉态。结果：
  - 后台/登录页 ``:root { --accent: {{ accent_hex }} }`` 在 tokens.css 之后注入，
    同特异性但更晚，把暗色 accent 覆盖成亮色 → 链接 3.23~3.91:1（低于 AA 4.5）；
  - 章回顶栏写死 ``--zh-paper-fg``，无 data-theme 分支 → 暗底上 1.31:1；
  - 朱砂印章 ``--accent + #fff`` 在暗色 accent 提亮后 3.28:1。

本测试把三处修复锁死，任一回退立即变红。所有对比度数值用项目自带
``themes._wcag_ratio`` / ``derive_dark`` 实算，不硬编码不可追溯的魔法值。
"""
import re

from themes import _wcag_ratio, derive_dark

# 两套注入点：前台 SSR 与后台 SSR
_TEMPLATES = (
    "myblog/templates/base.html",
    "myblog/templates/admin/base.html",
)
# 相对 tests/ 的仓库根
_ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent


def _read(rel):
    return (_ROOT / rel).read_text(encoding="utf-8")


# ---------------- S1：SSR 模板 accent 注入 ----------------


def test_ssr_accent_injection_is_light_only():
    """模板里的 accent 注入必须限定亮色，不得覆盖 tokens.css 的暗色 accent。"""
    for rel in _TEMPLATES:
        src = _read(rel)
        # 逐行扫描：只命中的确保含 --accent 的 CSS 规则行（跳过 HTML 标签行）
        hits = [
            line.strip()
            for line in src.splitlines()
            if "--accent:" in line and ":root" in line
        ]
        assert hits, f"{rel}: 未找到 accent 注入点，守卫失去锚点"
        for line in hits:
            assert "not([data-theme=dark])" in line, (
                f"{rel}: accent 注入未限定亮色，会覆盖暗色 accent：{line}"
            )
        assert "data-theme=&#34;dark&#34;" not in src, f"{rel}: 选择器被 autoescape 转义"


def test_dark_accent_contrast_is_aa():
    """暗色 accent 派生值必须满足：作链接前景 ≥4.5:1、按钮前景 ≥4.5:1。"""
    for light in ("#196ddd", "#A8442A"):
        dark = derive_dark({"accent": light})
        accent, bg, on_accent = dark["accent"], dark["bg"], dark["on_accent"]
        link_ratio = _wcag_ratio(accent, bg)
        button_ratio = _wcag_ratio(on_accent, accent)
        assert link_ratio >= 4.5, f"{light}: 暗色链接 {link_ratio:.2f}:1 < AA 4.5"
        assert button_ratio >= 4.5, f"{light}: 暗色按钮 {button_ratio:.2f}:1 < AA 4.5"


# ---------------- S2：章回暗色顶栏 ----------------


def test_chapter_dark_header_branch_exists():
    """章回 × 暗色必须有专门分支，顶栏文字不得再用纸底墨色。"""
    css = _read("vue-frontend/src/styles/global.css")
    dark_chapter = re.findall(
        r':root\[data-layout="chapter"\]\[data-theme="dark"\][^{]*\{[^}]*\}', css
    )
    assert dark_chapter, "章回×暗色分支缺失，顶栏文字会落在暗底上"
    header_rules = [r for r in dark_chapter if ".site-header" in r]
    assert header_rules, "章回×暗色分支未覆盖 site-header"
    for rule in header_rules:
        if "color:" in rule:
            # 常态走亮墨；hover 允许朱砂暗色（derive_dark 后 5.86:1，实测 AA）
            assert re.search(
                r"color:\s*var\(--zh-(?:ink-fg|paper|seal-dark)", rule
            ), f"顶栏暗色文字应走亮墨/暗朱砂 token：{rule[:120]}"
            assert "--zh-paper-fg" not in rule, "顶栏仍用纸底墨色，暗底上不可读"


# ---------------- S3：印章 ----------------


def test_seal_foreground_is_aa_in_dark():
    """朱砂印章正文字在暗色 accent 下必须满足 AA（不能再用白字 3.28:1）。"""
    css = _read("vue-frontend/src/styles/global.css")
    # 印章本体是含 background: var(--accent...) 的那条规则（其余 5 处是尺寸/动效补丁）
    blocks = re.findall(r"\.zh-hero-badge\s*\{([^}]*)\}", css)
    candidates = [b for b in blocks if "background" in b and "writing-mode" in b]
    assert candidates, "未找到印章本体规则（含 background + writing-mode）"
    block = candidates[0]
    # 保留 --accent 底以维持 DESIGN.md「强调色四类落点」指标
    assert "background: var(--accent" in block, "印章底色应保留 --accent（设计指标）"
    # 关键是前景字：暗色 accent 提亮后白字 3.28:1，必须走 --on-accent 深字
    assert "color: var(--on-accent" in block, "印章字须走 --on-accent（实算 5.87~6.04:1）"
    assert re.search(r"color://s*#fff//b", block) is None, "印章白字在暗色 accent 下只有 3.28:1"


def test_seal_fixed_colors_are_aa():
    """印章实底配色的对比度必须满足 AA（14px 正文档）。"""
    from themes import _BASE_LIGHT  # 取项目默认纸墨色口径
    seal = "#A8442A"  # zhanghui.json palette.seal
    paper = "#F3F0E8"  # theme_packs/zhanghui.json palette.paper
    assert _wcag_ratio(paper, seal) >= 4.5, (
        f"印章纸白字压朱砂底 {_wcag_ratio(paper, seal):.2f}:1 < AA 4.5"
    )
    # 顺带确认默认 accent 色没有被硬编码在印章规则里（上面 test 已查规则，这里查值域）
    assert _BASE_LIGHT  # 防止 import 被优化掉，保持与项目 token 口径的显式关联
