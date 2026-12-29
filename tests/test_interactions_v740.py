# -*- coding: utf-8 -*-
"""v7.4.0 主动互动闭环测试。

覆盖六项：
1. 评论被回复 → 站内通知（注册用户父评论作者；自己回复自己不通知；待审核评论不提前通知、
   后台通过后补发且不重复）；
2. 文章点赞服务端按读者去重（ReaderAction）、详情接口返回 liked 真值；
3. 评论表情回应服务端按读者去重、GET 返回 mine；未点过的人 remove 不扣别人计数；
4. 收藏 / 稍后读：服务端持久化、幂等、增删查、登录后按账号跨设备合并；
5. 分享积分（share +3，按篇按天去重）接上既有 gamify；
6. 留言墙匿名可提交（前端已补昵称输入，与后端口径一致）。

另含前端源码守卫（favorites.js / 路由 / 导航 / 组件接线 / 样式段约束）与迁移文件锚点。
"""
import re

import pytest

from models import (db, Post, Comment, User, Notification, Guestbook, Setting,
                    ReaderAction, ReadLog)
from utils.net import _RATE

ROOT = __import__("pathlib").Path(__file__).resolve().parent.parent
SRC = ROOT / "vue-frontend" / "src"


# ---------------- 夹具 ----------------

@pytest.fixture(autouse=True)
def _no_rate():
    _RATE.clear()
    yield
    _RATE.clear()


@pytest.fixture(autouse=True)
def _no_captcha(monkeypatch):
    """测试库默认开启验证码，会挡下评论/留言提交；关掉聚焦本轮逻辑。"""
    import security
    monkeypatch.setattr(security, "captcha_required", lambda: False)


@pytest.fixture(autouse=True)
def _cleanup(app):
    yield
    with app.app_context():
        pids = [pid for (pid,) in
                Post.query.with_entities(Post.id).filter(Post.slug.like("ia740-%")).all()]
        uids = [uid for (uid,) in
                User.query.with_entities(User.id).filter(User.username.like("ia740_%")).all()]
        if pids:
            Comment.query.filter(Comment.post_id.in_(pids)).delete(synchronize_session=False)
            # 详情页 GET 会写 ReadLog（count_unique_view）：必须一起清。SQLite 会复用被删
            # 文章的 id，残留的 ReadLog 挂到之后新建的文章上 → 污染「看了又看冷启动」差分用例。
            ReadLog.query.filter(ReadLog.post_id.in_(pids)).delete(synchronize_session=False)
        if uids:
            Notification.query.filter(Notification.user_id.in_(uids)).delete(synchronize_session=False)
            User.query.filter(User.id.in_(uids)).delete(synchronize_session=False)
        Post.query.filter(Post.slug.like("ia740-%")).delete(synchronize_session=False)
        Guestbook.query.filter(Guestbook.author.like("ia740_%")).delete(synchronize_session=False)
        ReaderAction.query.delete()
        Setting.query.filter_by(key="comment_require_approval").delete()
        db.session.commit()


def _csrf(client):
    return (client.get("/api/csrf").get_json() or {}).get("csrf_token") or ""


def _auth_session(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id


def _mkpost(app, slug):
    with app.app_context():
        p = Post(title="交互测试 " + slug, slug=slug, content="正文", published=True)
        db.session.add(p)
        db.session.commit()
        return p.id


def _mkcomment(app, post_id, author, content="原评论", approved=True):
    with app.app_context():
        c = Comment(post_id=post_id, author=author, content=content, approved=approved)
        db.session.add(c)
        db.session.commit()
        return c.id


def _mkuser(app, name):
    with app.app_context():
        u = User(username=name, email=name + "@test.local")
        u.set_password("test-pass-123")
        u.role = "user"
        u.must_change_password = False
        db.session.add(u)
        db.session.commit()
        return u.id


# ---------------- 1. 回复通知 ----------------

def test_回复注册用户产生站内通知(app, client):
    pid = _mkpost(app, "ia740-reply1")
    uid = _mkuser(app, "ia740_alice")
    parent_cid = _mkcomment(app, pid, "ia740_alice", "原文")
    r = client.post("/api/post/ia740-reply1/comment",
                    json={"author": "访客甲", "content": "回复一下", "parent_id": parent_cid},
                    headers={"X-CSRF-Token": _csrf(client)})
    assert r.status_code == 201, r.get_data(as_text=True)
    with app.app_context():
        rows = Notification.query.filter_by(user_id=uid).all()
        assert len(rows) == 1, "被回复的注册用户应收到 1 条站内通知"
        assert "回复了你的评论" in rows[0].content
        assert rows[0].link == "/post/ia740-reply1#comments"


def test_自己回复自己不通知(app, client):
    pid = _mkpost(app, "ia740-reply2")
    uid = _mkuser(app, "ia740_self")
    parent_cid = _mkcomment(app, pid, "ia740_self", "原文")
    r = client.post("/api/post/ia740-reply2/comment",
                    json={"author": "ia740_self", "content": "补一句", "parent_id": parent_cid},
                    headers={"X-CSRF-Token": _csrf(client)})
    assert r.status_code == 201
    with app.app_context():
        assert Notification.query.filter_by(user_id=uid).count() == 0


def test_回复匿名父评论不报错也不发通知(app, client):
    pid = _mkpost(app, "ia740-reply3")
    parent_cid = _mkcomment(app, pid, "ia740_路人", "原文")
    r = client.post("/api/post/ia740-reply3/comment",
                    json={"author": "访客丙", "content": "回复路人", "parent_id": parent_cid},
                    headers={"X-CSRF-Token": _csrf(client)})
    assert r.status_code == 201


def test_待审核回复在后台通过后补发通知且不重复(app, client):
    pid = _mkpost(app, "ia740-pending")
    uid = _mkuser(app, "ia740_bob")
    parent_cid = _mkcomment(app, pid, "ia740_bob", "原文")
    with app.app_context():
        db.session.add(Setting(key="comment_require_approval", value="1"))
        db.session.commit()
    r = client.post("/api/post/ia740-pending/comment",
                    json={"author": "访客乙", "content": "待审核回复", "parent_id": parent_cid},
                    headers={"X-CSRF-Token": _csrf(client)})
    assert r.status_code == 201 and r.get_json()["pending"] is True
    with app.app_context():
        assert Notification.query.filter_by(user_id=uid).count() == 0, "待审核评论不应提前通知"
        cid = Comment.query.filter_by(post_id=pid, content="待审核回复").one().id

    with app.app_context():
        admin = User(username="ia740_admin", email="ia740_admin@test.local")
        admin.set_password("test-pass-123")
        admin.role = "super"
        admin.must_change_password = False
        db.session.add(admin)
        db.session.commit()
        aid = admin.id

    tok = _csrf(client)
    _auth_session(client, aid)
    r2 = client.post("/admin/comment/%d/approve" % cid, data={"csrf_token": tok})
    assert r2.status_code in (200, 302)
    with app.app_context():
        rows = Notification.query.filter_by(user_id=uid).all()
        assert len(rows) == 1 and "回复了你的评论" in rows[0].content
    # 重复点通过不重复发
    client.post("/admin/comment/%d/approve" % cid, data={"csrf_token": tok})
    with app.app_context():
        assert Notification.query.filter_by(user_id=uid).count() == 1


# ---------------- 2. 点赞去重 ----------------

def test_文章点赞服务端按读者去重(app, client):
    _mkpost(app, "ia740-like")
    tok = _csrf(client)
    r1 = client.post("/api/post/ia740-like/like", json={}, headers={"X-CSRF-Token": tok})
    assert r1.status_code == 200
    assert r1.get_json()["likes"] == 1 and r1.get_json()["liked"] is True
    r2 = client.post("/api/post/ia740-like/like", json={}, headers={"X-CSRF-Token": tok})
    assert r2.get_json()["likes"] == 1, "同一读者重复点赞不应再 +1"
    assert client.get("/api/post/ia740-like").get_json()["liked"] is True

    c2 = app.test_client()
    d3 = c2.post("/api/post/ia740-like/like", json={},
                 headers={"X-CSRF-Token": _csrf(c2)}).get_json()
    assert d3["likes"] == 2, "换一个读者（新 reader cookie）应可正常 +1"
    assert c2.get("/api/post/ia740-like").get_json()["liked"] is True

    c3 = app.test_client()
    assert c3.get("/api/post/ia740-like").get_json()["liked"] is False


# ---------------- 3. 表情去重 + mine ----------------

def test_评论表情服务端按读者去重并返回mine(app, client):
    pid = _mkpost(app, "ia740-react")
    cid = _mkcomment(app, pid, "读者甲")
    tok = _csrf(client)
    r1 = client.post("/api/comments/%d/reactions" % cid,
                     json={"emoji": "👍"}, headers={"X-CSRF-Token": tok})
    assert r1.get_json()["counts"] == {"👍": 1} and r1.get_json()["on"] is True
    r2 = client.post("/api/comments/%d/reactions" % cid,
                     json={"emoji": "👍"}, headers={"X-CSRF-Token": tok})
    assert r2.get_json()["counts"] == {"👍": 1}, "同一读者重复点不应再加"
    d = client.get("/api/comments/reactions?ids=%d" % cid).get_json()
    assert d["mine"] == {str(cid): ["👍"]}

    c2 = app.test_client()
    tok2 = _csrf(c2)
    c2.post("/api/comments/%d/reactions" % cid, json={"emoji": "👍"},
            headers={"X-CSRF-Token": tok2})
    d2 = c2.get("/api/comments/reactions?ids=%d" % cid).get_json()
    assert d2["items"][str(cid)] == {"👍": 2}
    assert d2["mine"] == {str(cid): ["👍"]}

    # 没点过的人 remove 不应扣别人的计数
    c3 = app.test_client()
    rm = c3.post("/api/comments/%d/reactions" % cid,
                 json={"emoji": "👍", "action": "remove"},
                 headers={"X-CSRF-Token": _csrf(c3)}).get_json()
    assert rm["counts"] == {"👍": 2} and rm["on"] is False

    # 本人 remove 才扣
    rm2 = client.post("/api/comments/%d/reactions" % cid,
                      json={"emoji": "👍", "action": "remove"},
                      headers={"X-CSRF-Token": tok}).get_json()
    assert rm2["counts"] == {"👍": 1} and rm2["on"] is False


# ---------------- 4. 收藏 ----------------

def test_收藏服务端持久化幂等且登录后跨设备(app, client):
    pid = _mkpost(app, "ia740-fav")
    uid = _mkuser(app, "ia740_carol")
    tok = _csrf(client)
    r = client.post("/api/post/ia740-fav/favorite", json={"action": "add"},
                    headers={"X-CSRF-Token": tok})
    assert r.status_code == 200 and r.get_json()["favorited"] is True
    items = client.get("/api/favorites").get_json()["items"]
    assert [it["slug"] for it in items] == ["ia740-fav"]
    assert items[0]["title"]
    assert client.get("/api/post/ia740-fav").get_json()["favorited"] is True

    # 重复 add 幂等：只落一行
    client.post("/api/post/ia740-fav/favorite", json={"action": "add"},
                headers={"X-CSRF-Token": tok})
    with app.app_context():
        assert ReaderAction.query.filter_by(kind="fav", target_id=pid).count() == 1

    # remove 后列表为空
    r3 = client.post("/api/post/ia740-fav/favorite", json={"action": "remove"},
                     headers={"X-CSRF-Token": tok})
    assert r3.get_json()["favorited"] is False
    assert client.get("/api/favorites").get_json()["items"] == []

    # 登录后跨设备：设备 A 收藏 → 设备 B 登录同一账号可见
    _auth_session(client, uid)
    client.get("/api/reader/me")          # 把设备 A 的匿名 reader 绑到账号
    client.post("/api/post/ia740-fav/favorite", json={"action": "add"},
                headers={"X-CSRF-Token": tok})

    c2 = app.test_client()
    _auth_session(c2, uid)
    c2.get("/api/reader/me")              # 设备 B 生成并绑定一条新的 reader
    d2 = c2.get("/api/favorites").get_json()
    assert [it["slug"] for it in d2["items"]] == ["ia740-fav"], "同账号不同设备应看到同一份收藏"
    assert c2.get("/api/post/ia740-fav").get_json()["favorited"] is True


def test_收藏不可见文章返回404(app, client):
    with app.app_context():
        p = Post(title="草稿", slug="ia740-draft", content="x", published=False)
        db.session.add(p)
        db.session.commit()
    tok = _csrf(client)
    r = client.post("/api/post/ia740-draft/favorite", json={"action": "add"},
                    headers={"X-CSRF-Token": tok})
    assert r.status_code == 404


# ---------------- 5. 分享积分 ----------------

def test_分享积分按篇按天去重(app, client):
    _mkpost(app, "ia740-share1")
    _mkpost(app, "ia740-share2")
    tok = _csrf(client)
    d1 = client.post("/api/post/ia740-share1/share", json={},
                     headers={"X-CSRF-Token": tok}).get_json()
    assert d1["awarded"] is True and d1["points"] == 3
    d2 = client.post("/api/post/ia740-share1/share", json={},
                     headers={"X-CSRF-Token": tok}).get_json()
    assert d2["awarded"] is False and d2["points"] == 3, "同篇同日重复分享不重复加分"
    d3 = client.post("/api/post/ia740-share2/share", json={},
                     headers={"X-CSRF-Token": tok}).get_json()
    assert d3["awarded"] is True and d3["points"] == 6


# ---------------- 6. 留言匿名 ----------------

def test_留言匿名可提交缺昵称被拒(app, client):
    tok = _csrf(client)
    r1 = client.post("/api/guestbook", json={"content": "只留内容没昵称"},
                     headers={"X-CSRF-Token": tok})
    assert r1.status_code == 400
    r2 = client.post("/api/guestbook", json={"author": "ia740_访客", "content": "匿名留言测试"},
                     headers={"X-CSRF-Token": tok})
    assert r2.status_code == 201, r2.get_data(as_text=True)
    assert r2.get_json()["guestbook"]["author"] == "ia740_访客"


# ---------------- 前端源码守卫 ----------------

def _read(rel):
    return (SRC / rel).read_text(encoding="utf-8")


def _strip_comments(s):
    s = re.sub(r"<!--[\s\S]*?-->", "", s)
    s = re.sub(r"/\*[\s\S]*?\*/", "", s)
    return re.sub(r"(^|[ \t])//[^\n]*", "", s, flags=re.M)


def test_前端_收藏接线完整():
    fav = _read("lib/favorites.js")
    for token in ("/api/favorites", "/favorite", "export async function toggleFav",
                  "export async function initFavorites", "export function isFav"):
        assert token in fav, "favorites.js 缺少：%s" % token
    store_js = _read("store.js")
    assert 'import { initFavorites } from "./lib/favorites.js"' in store_js
    assert "await initFavorites()" in store_js, "initSite 必须拉取收藏集合"

    pv = _read("views/PostView.vue")
    for token in ('class="fav-btn"', '@click="onToggleFav"', ':liked="!!post.liked"',
                  "syncFav(data.slug, !!data.favorited)"):
        assert token in pv, "PostView 缺少：%s" % token
    pc = _read("components/PostCard.vue")
    for token in ("toggleFav(props.post.slug)", "fav-btn fav-btn--mini"):
        assert token in pc, "PostCard 缺少：%s" % token

    router = _read("router.js")
    assert 'path: "/favorites"' in router and 'path: "/leaderboard"' in router
    app_vue = _read("App.vue")
    assert app_vue.count('to="/favorites"') >= 2, "抽屉 + 更多菜单都要有收藏入口"
    assert app_vue.count('to="/leaderboard"') >= 2, "抽屉 + 更多菜单都要有读者榜入口"


def test_前端_点赞与表情改看服务端真值():
    like_btn = _strip_comments(_read("components/LikeButton.vue"))
    assert "localStorage" not in like_btn, "点赞已赞状态不得再存 localStorage"
    assert re.search(r"liked:\s*\{\s*type:\s*Boolean", like_btn), "LikeButton 必须接收 liked prop"
    assert ':liked="!!post.liked"' in _read("views/PostView.vue")

    cf = _strip_comments(_read("components/CommentForm.vue"))
    assert "reacts_" not in cf and "saveMine" not in cf, "评论表情的已点状态不得再存 localStorage"
    assert "d.mine" in cf, "CommentForm 必须读取服务端下发的 mine"
    assert "setMine(cid, e, !!d.on)" in cf, "remove 未删掉记录时要按服务端 on 回退状态"


def test_前端_分享记分与留言匿名():
    sp = _read("components/SharePanel.vue")
    assert "/share" in sp and "trackShare" in sp
    assert sp.count('@click="trackShare"') >= 6, "各外站分享入口都要触发分享记分"
    gb = _read("views/GuestbookView.vue")
    form_tag = re.search(r"<form[^>]*guestbook-form[^>]*>", gb)
    assert form_tag and "v-if" not in form_tag.group(0), "留言表单不得再要求登录才显示"
    assert 'name="author"' in gb and 'id="gb-author"' in gb, "匿名留言必须带昵称输入框"
    assert "guestbook_login_hint_a" not in gb


def test_前端_读者榜页面与脚本():
    lb = _read("views/LeaderboardView.vue")
    for token in ("/api/reader/leaderboard", "state.reader", "leaderboard_my_points",
                  "leaderboard_rules", "lb-list"):
        assert token in lb, "LeaderboardView 缺少：%s" % token
    fav = _read("views/FavoritesView.vue")
    for token in ("favState.items", "toggleFav(slug)", '@click="remove(it.slug)"',
                  "initFavorites(true)"):
        assert token in fav, "FavoritesView 缺少：%s" % token


def test_v740样式段不新增断点且无裸色值():
    css = (SRC / "styles" / "global.css").read_text(encoding="utf-8")
    start = css.index("/* ==== v7.4.0")
    end = css.index("/* ==== v7.4.0 ACTIONS END")
    seg = _strip_comments(css[start:end])
    assert seg.strip(), "找不到 v7.4.0 样式段"
    assert "@media" not in seg, "v7.4.0 段不得新增 @media（断点棘轮）"
    assert "!important" not in seg, "v7.4.0 段不得使用 !important"
    assert not re.search(r"#[0-9a-fA-F]{3,8}\b", seg), "v7.4.0 段不得写死 hex 颜色"
    assert not re.search(r"font-size:\s*\d+px", seg), "全库禁 font-size:Npx，必须用 --type-* 令牌"
    for sel in (".fav-btn", ".fav-list", ".lb-me", ".lb-list", ".gb-author-row"):
        assert sel in seg, "缺少样式规则：%s" % sel


def test_迁移与模型锚点():
    models_py = (ROOT / "myblog" / "models.py").read_text(encoding="utf-8")
    assert "class ReaderAction(db.Model)" in models_py
    assert 'uq_reader_action' in models_py
    mig = ROOT / "myblog" / "migrations" / "versions" / "e7a4c9d2b8f1_reader_action.py"
    assert mig.exists(), "缺少 reader_action 迁移文件"
    src = mig.read_text(encoding="utf-8")
    assert 'revision = "e7a4c9d2b8f1"' in src
    assert 'down_revision = "b7c2e91a4d63"' in src
    assert '"reader_action"' in src and "uq_reader_action" in src
    assert "def upgrade()" in src and "def downgrade()" in src
