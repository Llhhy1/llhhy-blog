# -*- coding: utf-8 -*-
"""v7.6.0 主题中心重做（外观中心 + 站点形象）守卫。

覆盖：
1. 模板信息架构：站点形象（头像/昵称/简介）在页面前部、高级设置默认折叠、
   原有主题包/预设/壁纸/工坊/主题库/JSON 全部保留且守卫 token 不丢。
2. themes.safe_logo_url：只认本站 /static/uploads/ 相对路径，脏值一律回空。
3. /api/site 下发 site_logo（含脏值清洗）。
4. POST /admin/theme-center/profile：权限（未登录 / 普通管理员 403、超管 302）、
   保存 site_name / site_description / site_logo、非法 logo 不覆盖旧值、留空清除、
   审计落库。
5. 前台：App.vue 顶栏与抽屉渲染头像 img；global.css 有 .logo-img 规则段。
"""
import pathlib
import re
import secrets
import uuid

from models import db, User, Setting, AuditLog, ROLE_SUPER, ROLE_ADMIN
from themes import safe_logo_url
from utils import _sign_csrf

ROOT = pathlib.Path(__file__).resolve().parents[1]
TC = ROOT / "myblog" / "templates" / "admin" / "theme_center.html"
APP = ROOT / "vue-frontend" / "src" / "App.vue"
CSS = ROOT / "vue-frontend" / "src" / "styles" / "global.css"


def _uid():
    return uuid.uuid4().hex[:10]


def _mkuser(role=ROLE_SUPER):
    u = User(username="tc76-" + _uid(), email="tc76-%s@test.local" % _uid())
    u.set_password("test-pass")
    u.role = role
    u.must_change_password = False
    db.session.add(u)
    db.session.commit()
    return u


def _auth(client, user_id):
    raw = secrets.token_hex(24)
    with client.application.app_context():
        tok = raw + "." + _sign_csrf(raw)
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["csrf_token"] = tok
    return tok


def _raw(key):
    row = Setting.query.filter_by(key=key).first()
    return row.value if row else None


def _put(key, val):
    row = Setting.query.filter_by(key=key).first()
    if row:
        row.value = val
    else:
        db.session.add(Setting(key=key, value=val))
    db.session.commit()


def _restore(snapshot):
    for k, v in snapshot.items():
        row = Setting.query.filter_by(key=k).first()
        if v is None:
            if row:
                db.session.delete(row)
        elif row:
            row.value = v
        else:
            db.session.add(Setting(key=k, value=v))
    db.session.commit()


def _cleanup(uids=(), audit_ids=()):
    if audit_ids:
        AuditLog.query.filter(AuditLog.id.in_(list(audit_ids))).delete(synchronize_session=False)
    for u in uids:
        usr = db.session.get(User, u)
        if usr:
            db.session.delete(usr)
    db.session.commit()


# ---------------------------------------------------------------------------
# 1. 模板信息架构
# ---------------------------------------------------------------------------

def test_模板三段式结构与站点形象入口():
    src = TC.read_text(encoding="utf-8")
    assert 'id="tc-brand"' in src, "缺少站点形象区块"
    assert 'id="tc-themes"' in src, "缺少换主题区块"
    assert '<details class="tc-adv" id="tc-adv">' in src, "高级设置应默认折叠（details 不带 open）"
    for tok in ('name="site_logo"', 'name="site_name"', 'name="site_description"',
                "站点昵称", "站点形象", 'id="logoPick"', 'id="logoLibBtn"',
                'id="logoLib"', "data-logo-url", 'id="logoClear"'):
        assert tok in src, "模板缺少站点形象要素：%s" % tok
    # 头像入口在主题网格之前（页面自上而下：摘要 → 形象 → 主题 → 高级）
    assert src.index('id="tc-brand"') < src.index('id="tc-themes"') < src.index('id="tc-adv"')


def test_模板保留旧功能与守卫_token():
    src = TC.read_text(encoding="utf-8")
    # v7.8.0：页面脚本迁到 static/admin-theme-center.js，脚本侧 token 从模板+JS 合并文本里查
    src_all = src + "\n" + (ROOT / "myblog/static/admin-theme-center.js").read_text(encoding="utf-8")
    # 旧守卫 token（test_theme_center / test_theme_library / test_wallpaper_media_ref / test_dream_theme_v710）
    for tok in ('data-pack="{{ p.id }}"', 'class="btn tc-apply"', "应用此主题",
                "tc_preview=1", "['dream', '梦屿']",
                "{% for it in media %}", "wp-lib-grid",
                "wp[wpLibTarget] = it.getAttribute('data-url')", "renderWp()",
                'id="tcRollbackBtn"', 'id="wsFields"', 'id="tcMarketGrid"', 'id="tcJson"'):
        assert tok in src_all, "模板丢了守卫 token：%s" % tok
    assert src.count("data-wplib=") >= 2, "亮色/暗色两个壁纸槽位都要能从媒体库选"
    for bad in ("setProperty", "applyThemeTokens", 'data-path="css"', 'data-path="tokens.dark'):
        assert bad not in src, "模板出现禁止 token：%s" % bad
    assert src.count("<style") == 1, "主题中心内联 <style> 块应保持 1 个（后台内联样式棘轮）"


# ---------------------------------------------------------------------------
# 2. safe_logo_url
# ---------------------------------------------------------------------------

def test_头像地址只认本站媒体库():
    assert safe_logo_url("/static/uploads/logo.png") == "/static/uploads/logo.png"
    assert safe_logo_url("  /static/uploads/2026/a.webp  ") == "/static/uploads/2026/a.webp"
    for bad in ("https://evil.example/x.png", "http://a.com/x.png", "javascript:alert(1)",
                "data:image/png;base64,AAAA", "/static/uploads/../../config.py",
                "/static/uploads/a.png?x=1", "/static/uploads/a.png#frag",
                "/static/uploads/a\\b.png", "", "   ", "logo.png", "/static/other.png"):
        assert safe_logo_url(bad) == "", "脏值应回空：%r" % bad
    assert safe_logo_url("/static/uploads/" + "a" * 400 + ".png") == "", "超长应回空"


# ---------------------------------------------------------------------------
# 3. /api/site 下发
# ---------------------------------------------------------------------------

def test_api_site_返回头像且清洗脏值(app, client):
    with app.app_context():
        snap = {k: _raw(k) for k in ("site_logo",)}
    try:
        with app.app_context():
            _put("site_logo", "/static/uploads/site-logo.png")
        d = client.get("/api/site").get_json()
        assert d.get("site_logo") == "/static/uploads/site-logo.png"

        with app.app_context():
            _put("site_logo", "javascript:alert(1)")
        d2 = client.get("/api/site").get_json()
        assert d2.get("site_logo") == "", "库里的脏值不能在 /api/site 原样下发"
    finally:
        with app.app_context():
            _restore(snap)


# ---------------------------------------------------------------------------
# 4. POST /admin/theme-center/profile
# ---------------------------------------------------------------------------

def test_保存站点形象需超管(app, client):
    r = client.post("/admin/theme-center/profile", data={"site_name": "x"})
    assert r.status_code == 403

    with app.app_context():
        admin = _mkuser(role=ROLE_ADMIN)
        aid = admin.id
    try:
        _auth(client, aid)
        r2 = client.post("/admin/theme-center/profile", data={"site_name": "x"})
        assert r2.status_code == 403
    finally:
        with app.app_context():
            _cleanup(uids=(aid,))


def test_保存站点形象写入三个字段并记审计(app, client):
    before_ids = []
    ids = []
    with app.app_context():
        snap = {k: _raw(k) for k in ("site_name", "site_description", "site_logo")}
        u = _mkuser()
        uid = u.id
        before_ids = [a.id for a in AuditLog.query.filter_by(action="theme").all()]
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/theme-center/profile", data={
            "site_name": "大帅的博客", "site_description": "记录 AI 与代码",
            "site_logo": "/static/uploads/ava.png",
        }, headers={"X-CSRF-Token": tok})
        assert r.status_code == 302, r.status_code
        assert "/admin/theme-center" in r.headers.get("Location", "")
        assert "#tc-brand" in r.headers.get("Location", "")
        with app.app_context():
            assert _raw("site_name") == "大帅的博客"
            assert _raw("site_description") == "记录 AI 与代码"
            assert _raw("site_logo") == "/static/uploads/ava.png"
            new = AuditLog.query.filter_by(action="theme").filter(
                ~AuditLog.id.in_(before_ids or [0])).all()
            assert any("站点形象" in (a.target or "") for a in new), "应写一条更新站点形象的审计"
            ids = [a.id for a in new]
        # 页面立即可见新昵称
        page = client.get("/admin/theme-center")
        assert page.status_code == 200
        assert "大帅的博客".encode("utf-8") in page.data
    finally:
        with app.app_context():
            _restore(snap)
            _cleanup(uids=(uid,), audit_ids=ids)


def test_非法头像地址不覆盖旧值而其余字段照常保存(app, client):
    with app.app_context():
        snap = {k: _raw(k) for k in ("site_name", "site_description", "site_logo")}
        _put("site_logo", "/static/uploads/old.png")
        u = _mkuser()
        uid = u.id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/theme-center/profile", data={
            "site_name": "新名字", "site_description": "d",
            "site_logo": "https://evil.example/x.png",
        }, headers={"X-CSRF-Token": tok})
        assert r.status_code == 302
        with app.app_context():
            assert _raw("site_logo") == "/static/uploads/old.png", "非法头像地址不得覆盖旧值"
            assert _raw("site_name") == "新名字", "其余字段应照常保存"
    finally:
        with app.app_context():
            _restore(snap)
            _cleanup(uids=(uid,))


def test_留空头像等于清除(app, client):
    with app.app_context():
        snap = {k: _raw(k) for k in ("site_name", "site_description", "site_logo")}
        _put("site_logo", "/static/uploads/old.png")
        u = _mkuser()
        uid = u.id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/theme-center/profile", data={
            "site_name": "n", "site_description": "d", "site_logo": "",
        }, headers={"X-CSRF-Token": tok})
        assert r.status_code == 302
        with app.app_context():
            assert _raw("site_logo") == "", "留空提交应清除头像"
    finally:
        with app.app_context():
            _restore(snap)
            _cleanup(uids=(uid,))


# ---------------------------------------------------------------------------
# 5. 前台渲染与样式
# ---------------------------------------------------------------------------

def test_前台顶栏与抽屉渲染头像():
    src = APP.read_text(encoding="utf-8")
    assert src.count('class="logo-img"') == 2, "顶栏 .logo 与抽屉 .drawer-logo 都要渲染头像"
    assert src.count("state.site.site_logo") >= 2, "头像应读 /api/site 下发的 site_logo"


def test_头像样式段存在且不新增断点():
    css = CSS.read_text(encoding="utf-8")
    start = css.index("v7.6.0 站点头像")
    end = css.index("v7.6.0 SITE LOGO END")
    seg = css[start:end]
    assert ".logo-img" in seg and ".drawer-logo .logo-img" in seg
    assert "@media" not in seg, "v7.6.0 样式段不得新增断点（断点棘轮）"
    assert "!important" not in seg
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", seg), "样式段不得写死 hex 颜色"
    assert "font-size" not in seg, "样式段不需要字号（避免绕开 --type-* 尺度）"
