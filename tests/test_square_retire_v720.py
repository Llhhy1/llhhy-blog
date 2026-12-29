# -*- coding: utf-8 -*-
"""v7.2.0 · 微动态轻撤（A 方案）守卫。

线上 `/api/moments` 长期 total=0，微动态从未被使用；保留博客圈 RSS 聚合，
把「广场」页收成「博客圈」，后台菜单同步撤掉微动态入口。

本文件钉住四件事：
1. `/square` 只剩博客圈：不再有发布框 / 我的动态 / 动态卡 / 点赞评论，也不再请求微动态接口；
2. 导航与面包屑改叫「博客圈」，i18n 补 circle、清理死键 square；
3. 后台导航不再出现微动态入口，但**后台页面/接口/表/移动端接口原样保留**（兼容旧链接与调用）；
4. 旧接口 `/api/moments` 仍可用（返回 200）。

变异验证（改任一处必须变红）：
- 把 `apiPost("/api/moment", …)` 加回 SquareView；把导航改回 `t('square')`；
- 在 admin/base.html 恢复微动态菜单；删掉 social.py 的 `/moments` 路由。
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SQ = ROOT / "vue-frontend" / "src" / "views" / "SquareView.vue"
APP = ROOT / "vue-frontend" / "src" / "App.vue"
STORE = ROOT / "vue-frontend" / "src" / "store.js"
ADMIN_BASE = ROOT / "myblog" / "templates" / "admin" / "base.html"
ADMIN_INIT = ROOT / "myblog" / "admin" / "__init__.py"
ADMIN_MOMENTS_PY = ROOT / "myblog" / "admin" / "moments.py"
SOCIAL_PY = ROOT / "myblog" / "api" / "social.py"
MODELS = ROOT / "myblog" / "models.py"
MOBILE = ROOT / "myblog" / "api" / "mobile.py"


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def _strip_comments(src):
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return re.sub(r"(?<!:)//[^\n]*", "", src)


def test_广场页只保留博客圈():
    src = _strip_comments(_read(SQ))
    assert "/api/feed/circle" in src, "博客圈聚合接口被误删"
    assert "sq-circle" in src and "sq-refresh" in src, "博客圈卡片/刷新按钮被误删"
    assert "to=\"/social\"" in src or "to='/social'" in src, "缺少去社交墙的入口"
    for gone in ("/api/moments", "/api/moment", "/api/social-accounts", "apiPost(",
                 "sq-composer", "sq-moment", "我的动态", "分享一条动态"):
        assert gone not in src, "广场页仍残留微动态 UI/请求：%s" % gone
    assert "loadMoments" not in src and "postMoment" not in src


def test_导航和面包屑改叫博客圈():
    app = _read(APP)
    assert app.count("t('circle')") >= 2, "桌面导航与抽屉导航都要改成博客圈文案"
    assert "t('square')" not in app, "导航仍在使用旧键 square"
    assert re.search(r"square:\s*[\"']博客圈[\"']", app), "面包屑里 /square 仍叫广场"
    store = _read(STORE)
    assert store.count('"circle":') >= 2, "i18n 需在 zh / en 两处都补 circle"
    assert '"circle": "博客圈"' in store and '"circle": "Blog Circle"' in store
    assert '"square":' not in store, "死键 square 仍留在词典里"


def test_后台移除微动态菜单但保留兼容():
    base = _read(ADMIN_BASE)
    assert "admin.moments" not in base, "后台导航仍有微动态入口"
    assert "微动态" not in base, "后台导航仍有微动态字样"
    # 兼容面：后台路由、接口、表、移动端接口一个都不能少
    assert ADMIN_MOMENTS_PY.exists(), "后台微动态页面被直接删掉（本次只撤菜单，不删代码）"
    assert "from . import moments" in _read(ADMIN_INIT)
    social = _read(SOCIAL_PY)
    assert '"/moments"' in social and '"/moment"' in social
    assert "class Moment(" in _read(MODELS) or "class Moment:" in _read(MODELS)
    assert "/mobile/moments" in _read(MOBILE)


def test_旧接口仍兼容返回200(client):
    r = client.get("/api/moments")
    assert r.status_code == 200, "旧微动态接口不应在轻撤后 404"
    d = r.get_json()
    assert isinstance(d, dict) and "items" in d
