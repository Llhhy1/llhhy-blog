# -*- coding: utf-8 -*-
"""v6.5.0 生态管理（后台）+ 实时统计口径守卫。

站主反馈：
- 生态页数字虚高（「总觉得很多人在用，其实没有」）→ 公开统计只算在线且未被隐藏的站点；
- 等 24 小时才清理太慢 → 在线窗口 2h、自动清理阈值 3h，后台可立即清理/逐条删除；
- 后台需要能**单独验证站点是否真实存在** → `/admin/ecosystem` + 服务端探测（走 outbound SSRF 防线）。

本文件守住：
1. 在线/隐藏口径：离线行、隐藏行不进公开统计；匿名行只计数不展示。
2. 后台核验：成功/非本系统/空 URL/出站被拒/HTTP 错误各自的结论；核验目标固定 `/api/health`。
3. 后台操作：立即清理、单条删除（清隐藏/核验元数据）、隐藏/恢复、核验落库。
4. 权限：未登录跳登录；普通管理员（ROLE_ADMIN）与普通用户进不来（403）；超管 200。
"""
import datetime
import secrets
import urllib.error
import uuid

import pytest

from models import db, Setting, EcosystemSite, User, ROLE_SUPER, ROLE_ADMIN, ROLE_USER
from _time import utcnow
from utils import _sign_csrf
import ecosystem


# ---------------------------------------------------------------- helpers

def _set(key, value):
    row = Setting.query.filter_by(key=key).first()
    if row:
        row.value = value
    else:
        db.session.add(Setting(key=key, value=value))
    db.session.commit()


def _wipe():
    Setting.query.filter(Setting.key.like("ecosystem%")).delete(synchronize_session=False)
    EcosystemSite.query.delete(synchronize_session=False)
    db.session.commit()


def _mk_site(key=None, url="https://site.example.com", version="6.4.0",
             listed=True, age_hours=0):
    now = utcnow()
    row = EcosystemSite(
        site_key=key or secrets.token_hex(16),
        url=url, version=version, listed=listed,
        first_seen=now - datetime.timedelta(hours=age_hours),
        last_seen=now - datetime.timedelta(hours=age_hours),
    )
    db.session.add(row)
    db.session.commit()
    return row


def _uid():
    return uuid.uuid4().hex[:12]


def _mkuser(role=ROLE_SUPER):
    u = User(username="eco-" + _uid(), email="eco-%s@test.local" % _uid())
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


def _cleanup_users(uids):
    for u in uids:
        row = db.session.get(User, u.id)
        if row:
            db.session.delete(row)
    db.session.commit()


class _FakeResp:
    def __init__(self, status=200, body=b'{"ok": true, "version": "6.4.0"}'):
        self.status = status
        self._body = body

    def read(self, n=-1):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture(autouse=True)
def _clean(app):
    with app.app_context():
        _wipe()
    yield
    with app.app_context():
        db.session.remove()
        _wipe()


# ---------------------------------------------------------------- 在线口径 / 隐藏

def test_公开统计只算在线且排除隐藏(app):
    with app.app_context():
        _mk_site(url="https://fresh.example.com", age_hours=0)
        _mk_site(url="https://anon.example.com", listed=False, age_hours=0)
        hidden = _mk_site(url="https://hidden.example.com", age_hours=0)
        _mk_site(url="https://stale.example.com", age_hours=4)
        assert ecosystem.set_site_hidden(hidden.site_key, True) is True

        s = ecosystem.stats()
        assert s["total"] == 2, "在线且可见：公开 1 + 匿名 1；隐藏与离线都不计入"
        assert s["online"] == s["active"] == 2
        assert s["listed"] == 1
        urls = [x["url"] for x in s["sites"]]
        assert urls == ["https://fresh.example.com"]
        assert "https://hidden.example.com" not in urls
        assert all("ago_minutes" in x for x in s["sites"])
        assert s["updated_at"]


def test_隐藏后公网接口与页面数据立即排除(app, client):
    with app.app_context():
        row = _mk_site(url="https://visible.example.com", age_hours=0)
        assert ecosystem.set_site_hidden(row.site_key, True) is True
        key = row.id
    d = client.get("/api/ecosystem/stats").get_json()
    assert d["total"] == 0 and d["online"] == 0
    assert d["sites"] == []
    assert d["online_hours"] == 2
    assert d["listed"] == 0
    with app.app_context():
        assert ecosystem.set_site_hidden(EcosystemSite.query.get(key).site_key, False) is True
    d2 = client.get("/api/ecosystem/stats").get_json()
    assert d2["total"] == 1 and len(d2["sites"]) == 1


def test_离线窗口与自动清理阈值收紧(app):
    assert ecosystem.ONLINE_HOURS == 2
    assert ecosystem.PRUNE_STALE_HOURS == 3
    with app.app_context():
        _mk_site(key="a" * 32, url="https://old.example.com", age_hours=4)
        _mk_site(key="b" * 32, url="https://new.example.com", age_hours=1)
        ecosystem.set_site_hidden("a" * 32, True)
        ecosystem._record_verify("a" * 32, {"ok": True, "status": 200, "message": "x"})
        removed = ecosystem.prune_stale_sites()
        assert removed == 1
        assert EcosystemSite.query.filter_by(site_key="a" * 32).first() is None
        assert EcosystemSite.query.filter_by(site_key="b" * 32).first() is not None
        assert "a" * 32 not in ecosystem.hidden_keys(), "删除后应清掉隐藏标记"
        assert "a" * 32 not in ecosystem.verify_results(), "删除后应清掉核验记录"


# ---------------------------------------------------------------- 核验探测

def test_核验成功识别本系统健康响应(app, monkeypatch):
    import outbound
    calls = []

    def fake_open(url, **kw):
        calls.append((url, kw))
        return _FakeResp(200, b'{"ok": true, "version": "6.4.0", "db": "up"}')

    monkeypatch.setattr(outbound, "open_url", fake_open)
    with app.app_context():
        row = _mk_site(url="https://demo.example.com/", age_hours=1)
        res = ecosystem.verify_site(row)
        assert res["ok"] is True
        assert res["status"] == 200
        assert res["version"] == "6.4.0"
        assert "已验证可达" in res["message"]
        assert calls[0][0] == "https://demo.example.com/api/health", "探测目标固定 /api/health"
        assert calls[0][1]["timeout"] == 6
        assert "allow_redirects" not in calls[0][1]
        saved = ecosystem.verify_results()[row.site_key]
        assert saved["ok"] is True and saved["checked_at"]


def test_核验区分非本系统与_http_错误(app, monkeypatch):
    import outbound
    monkeypatch.setattr(outbound, "open_url", lambda url, **kw: _FakeResp(200, b"<html>not api</html>"))
    res = ecosystem.probe_site("https://other.example.com")
    assert res["ok"] is False and res["status"] == 200
    assert "未返回本系统" in res["message"]

    def raise_404(url, **kw):
        raise urllib.error.HTTPError(url, 404, "Not Found", {}, None)

    monkeypatch.setattr(outbound, "open_url", raise_404)
    res2 = ecosystem.probe_site("https://gone.example.com")
    assert res2["ok"] is False and res2["status"] == 404
    assert "HTTP 404" in res2["message"]

    monkeypatch.setattr(outbound, "open_url", lambda url, **kw: _FakeResp(200, b""))
    res3 = ecosystem.probe_site("")
    assert res3["ok"] is False and "匿名站点" in res3["message"]


def test_核验走_ssrf_白名单拒绝时不发起请求(app, monkeypatch):
    import outbound

    def boom(url, **kw):
        raise outbound.OutboundRejected("内网地址")

    monkeypatch.setattr(outbound, "open_url", boom)
    res = ecosystem.probe_site("http://127.0.0.1:8080")
    assert res["ok"] is False and "出站安全校验" in res["message"]
    assert res["status"] == 0


def test_匿名站点不发起任何出站请求(app, monkeypatch):
    import outbound
    monkeypatch.setattr(outbound, "open_url", lambda *a, **k: pytest.fail("不应发起出站请求"))
    res = ecosystem.probe_site("")
    assert res["ok"] is False and res["status"] == 0


# ---------------------------------------------------------------- 后台权限 / 页面

def test_后台生态页权限(app, client):
    r = client.get("/admin/ecosystem")
    assert r.status_code == 403, "未登录访问超管页由 super_required 统一 403（与其他超管页一致）"

    with app.app_context():
        normal = _mkuser(ROLE_USER)
        admin = _mkuser(ROLE_ADMIN)
        sup = _mkuser(ROLE_SUPER)
        ids = (normal.id, admin.id, sup.id)
    try:
        _auth(client, ids[0])
        assert client.get("/admin/ecosystem").status_code == 403
        _auth(client, ids[1])
        assert client.get("/admin/ecosystem").status_code == 403
        _auth(client, ids[2])
        r = client.get("/admin/ecosystem")
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "生态管理" in html and "立即清理离线站点" in html
        assert "admin-sidebar" in html
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": i})() for i in ids])


def test_后台页面展示未登录不可见的侧栏入口():
    import os
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "myblog", "templates", "admin", "base.html"),
              encoding="utf-8") as f:
        src = f.read()
    assert "admin.ecosystem_admin" in src
    assert "生态管理" in src


# ---------------------------------------------------------------- 后台动作

def test_后台隐藏恢复与删除动作(app, client):
    with app.app_context():
        row = _mk_site(url="https://fake.example.com", age_hours=0)
        rid, key = row.id, row.site_key
        sup = _mkuser()
        uid = sup.id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/ecosystem/site/%d/hidden" % rid,
                        data={"csrf_token": tok, "hide": "1"})
        assert r.status_code == 302
        with app.app_context():
            assert key in ecosystem.hidden_keys()
        assert client.get("/api/ecosystem/stats").get_json()["total"] == 0

        r = client.post("/admin/ecosystem/site/%d/hidden" % rid,
                        data={"csrf_token": tok, "hide": "0"})
        assert r.status_code == 302
        with app.app_context():
            assert key not in ecosystem.hidden_keys()
        assert client.get("/api/ecosystem/stats").get_json()["total"] == 1

        # 再隐藏后删除：行、隐藏标记、核验记录都应消失
        with app.app_context():
            ecosystem.set_site_hidden(key, True)
            ecosystem._record_verify(key, {"ok": True, "status": 200, "message": "x"})
        r = client.post("/admin/ecosystem/site/%d/delete" % rid, data={"csrf_token": tok})
        assert r.status_code == 302
        with app.app_context():
            assert db.session.get(EcosystemSite, rid) is None
            assert key not in ecosystem.hidden_keys()
            assert key not in ecosystem.verify_results()
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": uid})()])


def test_后台立即清理离线站点(app, client):
    with app.app_context():
        old = _mk_site(url="https://dead.example.com", age_hours=3)
        fresh = _mk_site(url="https://alive.example.com", age_hours=0)
        old_id, fresh_id = old.id, fresh.id
        uid = _mkuser().id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/ecosystem/prune", data={"csrf_token": tok})
        assert r.status_code == 302
        with app.app_context():
            assert db.session.get(EcosystemSite, old_id) is None, "超过 2 小时无心跳应被立即清理"
            assert db.session.get(EcosystemSite, fresh_id) is not None
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": uid})()])


def test_后台核验按钮落库并可在页面看到结果(app, client, monkeypatch):
    import outbound
    monkeypatch.setattr(outbound, "open_url",
                        lambda url, **kw: _FakeResp(200, b'{"ok": true, "version": "6.4.0"}'))
    with app.app_context():
        row = _mk_site(url="https://real.example.com", age_hours=0)
        rid, key = row.id, row.site_key
        uid = _mkuser().id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/ecosystem/site/%d/verify" % rid,
                        data={"csrf_token": tok}, follow_redirects=True)
        assert r.status_code == 200
        html = r.get_data(as_text=True)
        assert "核验成功" in html
        with app.app_context():
            saved = ecosystem.verify_results()[key]
            assert saved["ok"] is True
            assert "v6.4.0" in saved["message"]
            # 核验不应伪造心跳：last_seen 不变，站点记录仍在
            assert db.session.get(EcosystemSite, rid) is not None
        html2 = client.get("/admin/ecosystem").get_data(as_text=True)
        assert "已验证可达" in html2
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": uid})()])


def test_删除不存在的记录不报错(app, client):
    with app.app_context():
        uid = _mkuser().id
    try:
        tok = _auth(client, uid)
        r = client.post("/admin/ecosystem/site/999999/delete",
                        data={"csrf_token": tok}, follow_redirects=True)
        assert r.status_code == 200
        assert "站点记录不存在" in r.get_data(as_text=True)
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": uid})()])


def test_后台动作需要_csrf(app, client):
    with app.app_context():
        row = _mk_site(url="https://x.example.com")
        rid = row.id
        uid = _mkuser().id
    try:
        _auth(client, uid)
        r = client.post("/admin/ecosystem/site/%d/delete" % rid, data={})
        assert r.status_code == 403, "缺少 CSRF token 必须被全局 CSRF 拦截（项目口径 403）"
        with app.app_context():
            assert db.session.get(EcosystemSite, rid) is not None
    finally:
        with app.app_context():
            _cleanup_users([type("U", (), {"id": uid})()])
