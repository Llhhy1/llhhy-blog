# -*- coding: utf-8 -*-
"""v7.10.0：系列篇号 + 随机漫游守卫。

覆盖的四类退化：
1. 系列 `index/total` 把不可见文章（隐私 / 回收站 / 未发布 / 定时未到）算进篇数或序号 → 泄漏存在性；
2. `/api/random` 抽中不可见文章，或结果被边缘缓存固定成同一篇（缺 `no-store`）；
3. 空库时 `/api/random` 不是 404 而是 500 / 200 空对象；
4. 前端入口 / 路由 / i18n 漏接（有页面没入口，或英文缺键静默退回中文）。
"""
import datetime
import io
import os
import secrets

from models import Post, Series, db
from _time import utcnow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel):
    with io.open(os.path.join(ROOT, *rel.split("/")), encoding="utf-8") as f:
        return f.read()


def _uid():
    return secrets.token_hex(4)


def _mk_series(app, n_visible=3):
    """建一个系列：n_visible 篇可见 + 1 篇隐私 + 1 篇回收站，按时间正序。"""
    uid = _uid()
    base = utcnow() - datetime.timedelta(minutes=10)
    with app.app_context():
        s = Series(name="系列-" + uid, slug="ser-" + uid)
        db.session.add(s)
        db.session.flush()
        visible = []
        for i in range(n_visible):
            p = Post(title="篇-%d-%s" % (i + 1, uid), slug="ss-%s-%d" % (uid, i),
                     content="正文", summary="摘要", published=True,
                     series_id=s.id, created_at=base + datetime.timedelta(minutes=i),
                     updated_at=base + datetime.timedelta(minutes=i))
            db.session.add(p)
            visible.append(p)
        hidden = []
        for kind, kw in (("private", {"is_private": True}),
                         ("trash", {"in_trash": True}),
                         ("draft", {"published": False}),
                         ("future", {"scheduled_at": utcnow() + datetime.timedelta(days=1)})):
            p = Post(title="藏-%s-%s" % (kind, uid), slug="sh-%s-%s" % (kind, uid),
                     content="正文", summary="摘要", series_id=s.id,
                     created_at=base + datetime.timedelta(minutes=20), **kw)
            db.session.add(p)
            hidden.append(p)
        db.session.commit()
        sid = s.id
        vis = [(p.slug, p.title) for p in visible]
        hid = [p.slug for p in hidden]
    return sid, vis, hid


def _cleanup(app, sid):
    with app.app_context():
        Post.query.filter_by(series_id=sid).delete(synchronize_session=False)
        Series.query.filter_by(id=sid).delete(synchronize_session=False)
        db.session.commit()


def test_系列返回篇号与总数且不可见文章不计入(app, client):
    sid, vis, hid = _mk_series(app, 3)
    try:
        for i, (slug, _title) in enumerate(vis):
            r = client.get("/api/post/" + slug)
            assert r.status_code == 200, r.get_data(as_text=True)[:200]
            s = (r.get_json() or {}).get("series")
            assert s and s["total"] == 3, "隐私/回收站/草稿/定时文章不得计入 total：%r" % (s,)
            assert s["index"] == i + 1, "第 %d 篇的 index 应为 %d，实际 %r" % (i + 1, i + 1, s)
        # 隐私/回收站等文章本身不可见
        for slug in hid:
            assert client.get("/api/post/" + slug).status_code == 404
    finally:
        _cleanup(app, sid)


def test_随机漫游返回可见文章且带_no_store(app, client):
    sid, vis, hid = _mk_series(app, 3)
    try:
        hidden_slugs = set(hid)
        for _ in range(8):
            r = client.get("/api/random")
            assert r.status_code == 200
            d = r.get_json()
            assert set(d.keys()) == {"slug", "title"}
            assert d["slug"] not in hidden_slugs, "随机结果抽中了不可见文章：%r" % d
            # 抽中任意可见文章都应能正常打开（共享测试库里有很多其他测试的文章）
            detail = client.get("/api/post/" + d["slug"])
            assert detail.status_code == 200, "随机结果必须是可见文章：%r" % d
            assert detail.get_json().get("title") == d["title"]
            assert "no-store" in (r.headers.get("Cache-Control") or ""), "缺 no-store 会被边缘缓存固定成同一篇"
    finally:
        _cleanup(app, sid)


def test_随机漫游无可见文章返回404(app, client, monkeypatch):
    import api.posts as posts_api
    monkeypatch.setattr(posts_api, "visible_posts_query",
                        lambda user=None: Post.query.filter(Post.id == -1))
    r = client.get("/api/random")
    assert r.status_code == 404
    assert r.get_json() == {"error": "no_posts"}
    assert "no-store" in (r.headers.get("Cache-Control") or "")


def test_随机漫游只接受_GET(client):
    # 全局 CSRF 闸门在路由之前：无令牌 POST 会先 403；带令牌才是 405。两者都不是 200。
    assert client.post("/api/random").status_code in (403, 405)


def test_前端入口路由与词典接通():
    router = _read("vue-frontend/src/router.js")
    assert 'path: "/random"' in router and "RandomView.vue" in router
    app_vue = _read("vue-frontend/src/App.vue")
    assert app_vue.count('to="/random"') >= 2, "抽屉与顶栏「更多」都要有随机漫游入口"
    assert "t('random')" in app_vue
    store = _read("vue-frontend/src/store.js")
    zh = store[store.index("  zh: {"):store.index("  en: {")]
    en = store[store.index("  en: {"):store.index("\n};")]
    for key in ("random", "random_loading", "random_empty", "random_failed"):
        assert ('"%s":' % key) in zh, "中文字典缺 %s" % key
        assert ('"%s":' % key) in en, "英文字典缺 %s" % key
    rv = _read("vue-frontend/src/views/RandomView.vue")
    assert 'apiGet("/api/random")' in rv and 'router.replace("/post/"' in rv


def test_文章页系列篇号与样式接通():
    pv = _read("vue-frontend/src/views/PostView.vue")
    assert "series-progress" in pv and "post.series.index" in pv and "post.series.total" in pv
    css = _read("vue-frontend/src/styles/global.css")
    assert ".series-progress" in css
    block = css.split(".series-progress", 1)[1].split("}", 1)[0]
    assert "font-size: var(--type-xs, 12px)" in block, "系列篇号字号必须走 token（禁止 px 字面量）"
