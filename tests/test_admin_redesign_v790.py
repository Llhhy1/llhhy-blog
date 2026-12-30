# -*- coding: utf-8 -*-
"""v7.9.0 后台视觉重做守卫。

背景：站主截图指出后台「胶囊按钮 + 一格一格卡片」难看，要求彻底重做。
落地：新增覆盖层 ``myblog/static/admin-ui.css``（现代中性设计：8~12px 圆角、
细发丝边框、无渐变、无装饰圆、无弹跳），并重写仪表盘模板（去渐变欢迎卡 /
胶囊按钮 / emoji 图标，改数据卡 + 线性 SVG 图标）。
"""
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def test_新样式层存在且加载顺序正确():
    base = _read("myblog/templates/admin/base.html")
    i_admin = base.index("filename='admin.css'")
    i_pages = base.index("filename='admin-pages.css'")
    i_ui = base.index("filename='admin-ui.css'")
    assert i_admin < i_pages < i_ui, "admin-ui.css 必须排在 admin.css / admin-pages.css 之后"
    assert "admin-ui.css') }}?v={{ admin_css_v }}" in base, "新样式层必须带版本戳"
    css = _read("myblog/static/admin-ui.css")
    assert len(css) > 5000, "admin-ui.css 过短，疑似被截断"


def test_胶囊与大圆角被收回():
    css = _read("myblog/static/admin-ui.css")
    assert "--ui-radius-pill: 8px;" in css, "按钮胶囊半径必须收回 8px"
    assert "--ui-radius-card: 12px;" in css
    assert "border-radius: 8px;" in css
    assert "body.admin .side-theme-toggle" in css
    assert "linear-gradient" not in css, "新样式层不得再引入渐变"


def test_仪表盘去渐变欢迎卡与胶囊按钮():
    dash = _read("myblog/templates/admin/dashboard.html")
    assert "hero-card" not in dash, "渐变欢迎卡应已移除"
    assert "hero-actions" not in dash
    for cls in ("dash-metrics", "dash-quick", "dash-tile", "dash-grid", "dash-alert"):
        assert cls in dash, "仪表盘缺少 %s" % cls
    assert "admin.quick_write" in dash and "随手写" in dash
    assert '_components.html' in dash, "仪表盘必须继续 import 后台组件宏"
    assert 'class="admin-table"' in dash
    assert "linear-gradient" not in dash


def test_仪表盘保留关键功能入口与数据():
    dash = _read("myblog/templates/admin/dashboard.html")
    for token in ("url_for('admin.new_post')", "url_for('admin.stats')",
                  "url_for('admin.my_posts')", "url_for('admin.content_calendar')",
                  "url_for('admin.comments')", "url_for('admin.manage_guestbook')",
                  "summary.total_visits", "summary.today_visits", "total_posts",
                  "total_comments", "pending_comments", "pending_guestbook",
                  "pagination", "csrf_input()", "data-confirm"):
        assert token in dash, "仪表盘缺少 %s" % token


def test_后台侧栏保留改密码入口():
    base = _read("myblog/templates/admin/base.html")
    assert "url_for('admin.change_password')" in base, "改密码入口不得随快捷操作面板一起丢失"
    assert "side-user-role" in base


def test_现代细节_表格与输入框():
    css = _read("myblog/static/admin-ui.css")
    assert "body.admin .admin-table tbody tr:hover" in css
    assert "font-variant-numeric: tabular-nums" in css
    assert 'body.admin .filter-form .ff-field input[type="text"]' in css
    assert "padding-left: 32px" in css, "筛选框搜索图标与文字不得重叠"
    assert "body.admin .data-table" in css, "插件页裸表 data-table 需补样式"


def test_暗色与移动端覆盖():
    css = _read("myblog/static/admin-ui.css")
    assert '[data-theme="dark"] body.admin' in css, "暗色需单独重定义后台变量"
    assert "@media (max-width: 760px)" in css
    assert "body.admin .dash-metrics" in css and "repeat(2, minmax(0, 1fr))" in css
    assert "body.admin .admin-hamburger" in css, "手机端汉堡按钮需白底细边化"
    assert "body.admin .stats-page .range-switch .btn.btn-active" in css


def test_抽屉菜单字号与间距不再被压回小号():
    """v7.9.1：admin-ui.css 高特异性规则曾把 ≤1100px 抽屉菜单压回 13px / 7px 内边距。"""
    css = _read("myblog/static/admin-ui.css")
    assert "@media (max-width: 1100px)" in css
    drawer = css.split("@media (max-width: 1100px)", 1)[1]
    assert "body.admin .admin-sidebar .side-nav a" in drawer
    assert "min-height: 44px;" in drawer, "抽屉菜单触控目标需 ≥44px"
    assert "padding: 12px 14px;" in drawer
    assert "font-size: var(--type-base, 15px);" in drawer
    assert "gap: 4px;" in drawer
    assert "padding: 9px 12px;" in css, "桌面侧栏菜单间距同步放大"
