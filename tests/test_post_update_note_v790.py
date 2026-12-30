# -*- coding: utf-8 -*-
"""v7.9.0 文章更新标记（「更新于」+ 更新说明）守卫。

核心语义：
- `Post.updated_at` 不再带 `onupdate`：阅读量 +1 的 commit 不得刷新它（此前 sitemap
  lastmod / JSON-LD dateModified 拿到的其实是「最后一次被浏览时间」）；
- 只有 `update_post_core` 里正文或标题真正改动时才显式写 `updated_at`；
- `update_note` 随表单保存，缺省不覆盖（移动端老客户端不带该字段）；
- 公开接口返回 `updated_at` + `update_note`，文章页按「跨天或带说明」展示。
"""
import os
import secrets

import pytest

from admin._helpers import update_post_core
from models import Post, User, ROLE_SUPER, db
from _time import utcnow

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _r():
    return secrets.token_hex(4)


@pytest.fixture()
def _cleanup(app):
    slug_prefix = "upd790-"
    yield
    with app.app_context():
        Post.query.filter(Post.slug.like(slug_prefix + "%")).delete(synchronize_session=False)
        User.query.filter(User.username.like("upd790_%")).delete(synchronize_session=False)
        db.session.commit()


def _mk(app, slug):
    with app.app_context():
        u = User(username="upd790_" + _r(), email="u@example.com", role=ROLE_SUPER,
                 must_change_password=False)
        u.set_password("Passw0rd!23")
        p = Post(title="更新标记测试 " + slug, slug=slug, content="原始正文",
                 published=True, created_at=utcnow(), updated_at=utcnow())
        db.session.add(u)
        db.session.add(p)
        db.session.commit()
        return u.id, p.id


def _form(**kw):
    base = {"title": "", "content": "", "summary": "", "published": "on"}
    base.update(kw)
    return base


# ---------- 后端语义 ----------

def test_view_increment_does_not_bump_updated_at(app, client, _cleanup):
    _, pid = _mk(app, "upd790-view-" + _r())
    with app.app_context():
        before = db.session.get(Post, pid).updated_at
    # 触发一次「真实阅读」：views +1 并 commit（旧实现会顺带刷新 updated_at）
    with app.app_context():
        p = db.session.get(Post, pid)
        slug = p.slug
    r = client.get("/api/post/" + slug)
    assert r.status_code == 200
    with app.app_context():
        p = db.session.get(Post, pid)
        assert p.views >= 1
        assert p.updated_at == before, "阅读量 +1 不得刷新 updated_at（v7.9.0 修复）"


def test_content_edit_bumps_updated_at_and_saves_note(app, _cleanup):
    uid, pid = _mk(app, "upd790-edit-" + _r())
    with app.app_context():
        p = db.session.get(Post, pid)
        u = db.session.get(User, uid)
        old = p.updated_at
        err = update_post_core(p, _form(title=p.title, content="改过的正文",
                                        update_note="补充第 3 节数据"), u)
        assert err == ""
        assert p.updated_at > old, "正文改动后 updated_at 必须刷新"
        assert p.update_note == "补充第 3 节数据"


def test_meta_only_edit_does_not_bump_updated_at(app, _cleanup):
    uid, pid = _mk(app, "upd790-meta-" + _r())
    with app.app_context():
        p = db.session.get(Post, pid)
        u = db.session.get(User, uid)
        old = p.updated_at
        err = update_post_core(p, _form(title=p.title, content=p.content,
                                        summary="只改摘要", update_note="旧说明"), u)
        assert err == ""
        assert p.updated_at == old, "只改摘要/更新说明不刷新「更新于」"
        assert p.summary == "只改摘要"
        assert p.update_note == "旧说明"


def test_missing_update_note_key_keeps_existing_note(app, _cleanup):
    """移动端老客户端不传 update_note：不能把已有说明清空。"""
    uid, pid = _mk(app, "upd790-keep-" + _r())
    with app.app_context():
        p = db.session.get(Post, pid)
        u = db.session.get(User, uid)
        p.update_note = "原说明"
        db.session.commit()
        err = update_post_core(p, _form(title=p.title, content="再改一次"), u)
        assert err == ""
        assert p.update_note == "原说明"
        assert p.updated_at > p.created_at


def test_api_exposes_updated_at_and_note(app, client, _cleanup):
    uid, pid = _mk(app, "upd790-api-" + _r())
    with app.app_context():
        p = db.session.get(Post, pid)
        u = db.session.get(User, uid)
        update_post_core(p, _form(title=p.title, content="新正文", update_note="修正错别字"), u)
        slug = p.slug
    d = client.get("/api/post/" + slug).get_json()
    assert d["update_note"] == "修正错别字"
    assert d["updated_at"], "详情接口要返回 updated_at"
    assert d["updated_at"] >= d["created_at"]


# ---------- 结构 / 前端接线 ----------

def _read(*parts):
    with open(os.path.join(ROOT, *parts), encoding="utf-8") as f:
        return f.read()


def test_model_and_migration_anchor():
    models_src = _read("myblog", "models.py")
    assert "update_note = db.Column(db.String(300)" in models_src
    # Post.updated_at 不能再带 onupdate
    block = models_src.split("class Post(db.Model):", 1)[1].split("class ", 1)[0]
    assert "updated_at = db.Column(db.DateTime, default=utcnow)\n" in block
    assert "updated_at = db.Column(db.DateTime, default=utcnow, onupdate=utcnow)" not in block
    mig = _read("myblog", "migrations", "versions", "a9c4e7b1d2f3_post_update_note.py")
    assert 'revision = "a9c4e7b1d2f3"' in mig
    assert 'down_revision = "f3b8d1c6a2e4"' in mig
    assert "update_note" in mig and "UPDATE post SET updated_at = created_at" in mig


def test_frontend_and_admin_wiring():
    pv = _read("vue-frontend", "src", "views", "PostView.vue")
    assert "post-updated" in pv and "post.update_note" in pv
    assert "showUpdated" in pv
    ep = _read("myblog", "templates", "admin", "edit_post.html")
    assert 'name="update_note"' in ep and 'id="update_note"' in ep
    common = _read("myblog", "api", "common.py")
    assert '"update_note": p.update_note or ""' in common
    assert '"updated_at": fmt_bj(p.updated_at' in common
