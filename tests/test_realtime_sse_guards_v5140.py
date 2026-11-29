# -*- coding: utf-8 -*-
"""v5.14.0 SSE 守卫补强（第二轮 QA）。

第一轮变异验证里，`tests/test_realtime_sse_v5140.py` 有 4 个变异**存活**（改坏源码、测试仍绿）。
本文件每一条都对应其中一个存活变异，目标是「把变异杀掉」：

| 变异 | 改坏的源码 | 旧守卫为什么看不到 | 本文件的用例 |
|---|---|---|---|
| M2a | 去掉 `release()` 的幂等保护 | 旧用例只断言 release×3 后计数为 0，被 `>0` 下限掩盖 | `test_旧连接的release回调不能偷走新连接的名额` |
| M4a | 生成器 `if is_admin:` → `if True:` | 旧用例对普通用户流只取 2 帧，pending 是第 3 帧 | `test_普通用户流读满五帧也没有pending` |
| M4b | 路由 `is_admin = bool(user)` | 旧用例全部直接调生成器，没有一条经过路由 | `test_经路由_普通用户与匿名收不到pending_管理员收得到` |
| M7 | 生成器 `cursor = 0`（回放历史） | 旧用例只测 `_notification_cursor()` 函数本身 | `test_生成器不回放连接前的旧通知_只推连接后的新通知` |

与 `test_realtime_sse_v5140.py` 的分工：那边守「帧格式 / 503 / 名额 / 隔离」的正面行为，
这边专守「改坏之后一定会红」的回归面。两个文件都只依赖 `myblog/realtime.py` 的公开行为，
不读源码文本。
"""

import itertools
import json
import secrets

import pytest

import realtime
from models import ROLE_ADMIN, ROLE_USER, Notification, User, db


# ---------- 工具 ----------


def _mk_user(app, role=ROLE_USER):
    with app.app_context():
        u = User(username="rtg-" + secrets.token_hex(4),
                 email="rtg-%s@test.local" % secrets.token_hex(4))
        u.set_password("test-pass")
        u.role = role
        u.must_change_password = False
        db.session.add(u)
        db.session.commit()
        return u.id


def _mk_notification(app, user_id, content):
    with app.app_context():
        n = Notification(user_id=user_id, content=content, link="/post/guard")
        db.session.add(n)
        db.session.commit()
        return n.id


def _fast(app, monkeypatch):
    """tick 压到下限；心跳间隔打桩为 0、sleep 不等待 —— 让每轮循环都吐帧，用例毫秒级跑完。

    正常心跳 15 秒一帧，等到它才能看到「第 3 帧之后」的内容；打桩为 0 后
    ready / online 之后每轮都会跟着一帧 `hb`，于是「某个事件**始终不出现**」
    可以在几帧之内下结论，而不必白等 15 秒。
    """
    app.config["SSE_TICK_SECONDS"] = 0.5
    app.config["SSE_ONLINE_INTERVAL"] = 5
    monkeypatch.setattr(realtime, "_HEARTBEAT_SECONDS", 0.0)
    monkeypatch.setattr(realtime.time, "sleep", lambda _s: None)
    return app


def _take(gen, n):
    """取前 n 帧后立刻关闭生成器（不 close 会把名额漏在池子里）。"""
    try:
        return list(itertools.islice(gen, n))
    finally:
        gen.close()


def _events(frames):
    """把帧文本切成事件名列表，例如 ['ready', 'online', 'hb']。"""
    out = []
    for f in frames:
        for line in f.splitlines():
            if line.startswith("event: "):
                out.append(line[len("event: "):])
    return out


@pytest.fixture(autouse=True)
def _reset_active():
    yield
    realtime._active_count = 0


@pytest.fixture
def client_as(app, client):
    """返回一个「把 client 的会话设成某个 user_id」的函数。"""
    def _bind(user_id):
        with client.session_transaction() as sess:
            sess["user_id"] = user_id
            sess["session_version"] = 0
        return client
    return _bind


def _read_stream(resp, n):
    """从流式响应里读 n 个块（每块 = 一帧），读完立刻关闭，归还名额。"""
    try:
        chunks = list(itertools.islice(resp.response, n))
        return [c.decode("utf-8") if isinstance(c, bytes) else c for c in chunks]
    finally:
        resp.close()


# ---------- M2a：release 幂等 ----------


def test_旧连接的release回调不能偷走新连接的名额(app):
    """幂等保护的真实用途不是「防负数」（`>0` 下限已经管了），而是防「旧回调重复执行时
    把**别人**占的名额减掉」。

    场景：A 拿到最后一个名额 → A 断开归还 → B 拿到这个名额 →
    响应关闭时 `call_on_close` 与生成器 finally 又各调了一次 **A 的** release。
    没有幂等保护的话计数会被减成 0，此时第 3 条连接 `acquire` 会**超限放行**。

    变异 M2a（去掉 `if released: return`）下：active 变 0、第三次 acquire 返回回调 → 红。
    """
    with app.app_context():
        release_a = realtime.acquire(1)
        assert release_a is not None
        release_a()
        assert realtime.active_connections() == 0

        release_b = realtime.acquire(1)
        assert release_b is not None
        assert realtime.active_connections() == 1

        # A 的回调被重复触发（call_on_close + finally 双路径）
        release_a()
        release_a()

        assert realtime.active_connections() == 1, "旧连接的回调把新连接的名额减掉了"
        assert realtime.acquire(1) is None, "名额已被偷走：上限被突破，第 3 条连接被放行"
        release_b()
        assert realtime.active_connections() == 0


# ---------- M4a：生成器 is_admin ----------


def test_普通用户流读满五帧也没有pending(app, monkeypatch):
    """pending 是 ready、online 之后的**第 3 帧**；旧用例对普通用户只取 2 帧，
    所以把 `if is_admin:` 改成 `if True:` 仍然绿。这里读到第 5 帧。"""
    _fast(app, monkeypatch)
    uid = _mk_user(app)

    with app.app_context():
        frames = _take(realtime.event_stream(user_id=uid, is_admin=False), 5)

    events = _events(frames)
    assert events[:2] == ["ready", "online"], "帧序列不符合预期，用例前提被破坏：%r" % (frames,)
    assert len(events) == 5, "必须真的读到 5 帧（心跳打桩为 0 后每轮一帧 hb）：%r" % (events,)
    assert "pending" not in events, "普通用户的流里出现了 pending：%r" % (frames,)
    assert "hb" in events, "第 3 帧之后应当是心跳帧（证明已经读过了 pending 本该出现的位置）"


def test_管理员流第三帧就是pending(app, monkeypatch):
    """对照：同一条流、同样取 5 帧，管理员的 pending 出现在第 3 帧。
    没有这条，上面那条「没有 pending」可能只是因为 pending 根本不在前 5 帧里。"""
    _fast(app, monkeypatch)
    admin_id = _mk_user(app, role=ROLE_ADMIN)

    with app.app_context():
        frames = _take(realtime.event_stream(user_id=admin_id, is_admin=True), 5)

    assert _events(frames)[:3] == ["ready", "online", "pending"]


# ---------- M4b：路由层的 is_admin 判定 ----------


def test_经路由_普通用户与匿名收不到pending_管理员收得到(app, client, client_as, monkeypatch):
    """必须**经过路由**：`is_admin` 是在 `api/realtime.py` 里按角色算出来的，
    直接调生成器传 `is_admin=False` 的用例永远碰不到那行代码。

    变异 M4b（`is_admin = bool(user)`）下：普通用户的流第 3 帧就是 pending → 红。
    """
    _fast(app, monkeypatch)
    app.config["SSE_MAX_CONNECTIONS"] = 4
    user_id = _mk_user(app, role=ROLE_USER)
    admin_id = _mk_user(app, role=ROLE_ADMIN)

    def stream_events(who):
        r = client_as(who).get("/api/realtime/stream", buffered=False)
        try:
            assert r.status_code == 200, "应该建连成功（200），而不是 503"
            return _events(_read_stream(r, 5))
        finally:
            r.close()

    anon = stream_events(None)
    assert anon[:2] == ["ready", "online"]
    assert "pending" not in anon, "匿名流里出现了 pending：%r" % (anon,)

    user = stream_events(user_id)
    assert user[:2] == ["ready", "online"]
    assert len(user) == 5
    assert "pending" not in user, "登录的普通用户收到了只有管理员才该收的待审计数：%r" % (user,)

    admin = stream_events(admin_id)
    assert "pending" in admin, "管理员的流里应当有 pending：%r" % (admin,)

    # 三条流都关掉后名额必须全部归还（顺带守住「读满 5 帧再关」不漏名额）
    assert realtime.active_connections() == 0


# ---------- M7：游标 ----------


def _notification_ids(frames):
    """从帧列表里解出所有 notification 帧的 data.id。"""
    out = []
    for f in frames:
        if f.startswith("event: notification\n"):
            out.append(json.loads(f.split("data: ", 1)[1])["id"])
    return out


def test_生成器不回放连接前的旧通知_只推连接后的新通知(app, monkeypatch):
    """`_notification_cursor()` 本身正确不代表生成器用了它：旧用例只测函数。
    这里跑的是真正的 `event_stream`。

    变异 M7（`cursor = 0`）下：连接后第一批帧里就回放旧通知 → 红。
    """
    _fast(app, monkeypatch)
    uid = _mk_user(app)
    old_id = _mk_notification(app, uid, "旧通知-不应被推")

    with app.app_context():
        gen = realtime.event_stream(user_id=uid, is_admin=False)
        try:
            # ① 连接后的前 4 帧：ready、online、然后是心跳 —— 不能有历史通知。
            #    （这里不用 _take：它取完就 close，而下面还要接着读同一条流）
            first = list(itertools.islice(gen, 4))
            assert _events(first)[:2] == ["ready", "online"]
            assert _notification_ids(first) == [], "回放了连接之前的历史通知（游标没生效）：%r" % (first,)

            # ② 连接之后再来一条：必须推，且 id 只能是新的这条
            new_id = _mk_notification(app, uid, "新通知-应当被推")
            later = list(itertools.islice(gen, 4))
        finally:
            gen.close()

    assert len(later) == 4, "流在第二次读取前就结束了：%r" % (later,)
    pushed = _notification_ids(later)
    assert pushed == [new_id], "推送的 id 不对：旧=%s 新=%s 实推=%r" % (old_id, new_id, pushed)
    note = [f for f in later if f.startswith("event: notification\n")][0]
    assert json.loads(note.split("data: ", 1)[1])["content"] == "新通知-应当被推"
