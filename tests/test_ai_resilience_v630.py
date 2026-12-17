# -*- coding: utf-8 -*-
"""v6.3.0 AI 稳定化守卫（「AI 时好时坏」的系统性修复）。

背景：站主反馈 AI 时好时坏。根因不是玄学，是 6 个工程问题：
1. `_llm_chat` timeout=90s，长于常见反向代理 60s 截断 → 前端 504、后端仍在跑；
2. 一次网络抖动 / 429 就整次失败，无重试退避；
3. 解析只认行首精确「标签建议」+ 全角冒号，模型加粗 / 半角冒号就解析失败；
4. 生成失败没有可见状态（不知道上次什么时候成功、为什么失败）；
5. 后台单篇 / 批量生成同步阻塞 90s，占住 gunicorn 并发槽；
6. 失败不能覆盖上一次成功的摘要/标签。

本文件守住：
- 解析容错（加粗 / 前缀 / 中英文冒号 / 无标签行 / 标签行在前）
- 默认超时 30s
- 重试矩阵：503/429/超时各重试 1 次后成功；401 不重试；两次 503 重试后失败
- 失败不覆盖旧摘要/旧标签，且状态有记录
- 成功走容错解析落库并记录成功时间
- 后台单篇 / 批量改后台任务（提交带 task=；任务函数在 app context 下落库）
- 管理页展示「上次成功 / 上次失败 + 错误原因」与任务轮询
"""
import json
import pathlib
import secrets
import urllib.error

import pytest

from models import db, Post, Setting, User, ROLE_SUPER
from utils import _sign_csrf
from utils.settings import get_setting

_KEY_SNAPSHOT = ("games_llm_on", "games_llm_base", "games_llm_key_enc",
                 "games_llm_model", "ai_llm_status")


def _uid():
    return secrets.token_hex(6)


# ---------------------------------------------------------------- fixtures

@pytest.fixture
def llm_settings(app):
    """配好一份 fake LLM 设置；用例结束恢复原值（共享测试库，不能留污染）。"""
    with app.app_context():
        old = {k: get_setting(k, None) for k in _KEY_SNAPSHOT}

        def _put(k, v):
            s = Setting.query.filter_by(key=k).first()
            if s:
                s.value = v
            else:
                db.session.add(Setting(key=k, value=v))

        _put("games_llm_on", "1")
        _put("games_llm_base", "https://llm.example.test/v1")
        _put("games_llm_key_enc", "ENC")
        _put("games_llm_model", "test-model")
        Setting.query.filter_by(key="ai_llm_status").delete()
        db.session.commit()
        try:
            yield
        finally:
            for k, v in old.items():
                s = Setting.query.filter_by(key=k).first()
                if v is None:
                    if s:
                        db.session.delete(s)
                elif s:
                    s.value = v
                else:
                    db.session.add(Setting(key=k, value=v))
            db.session.commit()


class _Resp:
    def __init__(self, payload):
        self._data = json.dumps(payload).encode("utf-8")

    def read(self):
        return self._data

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _ScriptedOpener:
    """按脚本依次抛异常 / 返回响应，并记录每次 open 的 timeout 与请求体。"""

    def __init__(self, script):
        self.script = list(script)
        self.calls = []

    def open(self, req, timeout=None):
        self.calls.append({"url": req.full_url, "timeout": timeout,
                           "body": json.loads(req.data.decode("utf-8"))})
        step = self.script.pop(0)
        if isinstance(step, BaseException):
            raise step
        return step


def _http_err(code, msg="err"):
    return urllib.error.HTTPError("https://llm.example.test/v1/chat/completions",
                                  code, msg, {}, None)


def _ok_resp(text="正常输出"):
    return _Resp({"choices": [{"message": {"content": text}}]})


def _patch_llm(monkeypatch, script):
    import api.ai as ai_mod
    opener = _ScriptedOpener(script)
    sleeps = []
    monkeypatch.setattr(ai_mod, "decrypt_secret", lambda enc: "sk-test")
    monkeypatch.setattr(ai_mod, "_llm_opener", lambda: opener)
    monkeypatch.setattr(ai_mod.time, "sleep", lambda s: sleeps.append(s))
    return ai_mod, opener, sleeps


def _mk_super(app):
    with app.app_context():
        name = "ai630-" + _uid()
        u = User(username=name, email=name + "@test.local")
        u.set_password("test-pass-123")
        u.role = ROLE_SUPER
        u.must_change_password = False
        db.session.add(u)
        db.session.commit()
        return u.id, (u.session_version or 0), name


def _auth(app, client, user_id, version=0):
    with app.app_context():
        raw = secrets.token_hex(24)
        tok = raw + "." + _sign_csrf(raw)
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["session_version"] = version
        sess["csrf_token"] = tok
    return tok


def _mk_post(app, slug, content="AI 稳定化测试正文", summary=None, tags=None):
    with app.app_context():
        p = Post(title="AI 稳定化 " + slug, slug=slug, content=content, published=True)
        p.ai_summary = summary
        p.ai_tags = tags
        db.session.add(p)
        db.session.commit()
        return p.id


def _cleanup(app, slug, uid):
    with app.app_context():
        Post.query.filter_by(slug=slug).delete()
        u = db.session.get(User, uid)
        if u:
            db.session.delete(u)
        Setting.query.filter_by(key="ai_llm_status").delete()
        db.session.commit()


# ---------------------------------------------------------------- 解析容错

def test_parse_tolerates_markdown_prefix_and_colons():
    from api.ai import parse_ai_summary_reply
    # 加粗 + 全角冒号（模型最常见格式）
    assert parse_ai_summary_reply("这是摘要正文。\n**标签建议：** 技术, 博客") == ("这是摘要正文。", "技术, 博客")
    # 半角冒号 + 行首列表符
    assert parse_ai_summary_reply("第一段\n第二段\n- 标签建议: Python、后端") == ("第一段\n第二段", "Python、后端")
    # 标签行在摘要之前也能拆开
    s, t = parse_ai_summary_reply("**标签建议**：随笔\n真正的摘要")
    assert t == "随笔" and s == "真正的摘要"
    # 没有标签行：整段当摘要，标签留空
    assert parse_ai_summary_reply("只有一段摘要，没有标签行") == ("只有一段摘要，没有标签行", "")
    # 只有标签行：摘要为空（由调用方报「模型返回为空」）
    assert parse_ai_summary_reply("标签建议：孤立标签") == ("", "孤立标签")
    assert parse_ai_summary_reply("") == ("", "")
    assert parse_ai_summary_reply("> **标签建议：** 引用内标签\n摘要行") == ("摘要行", "引用内标签")


# ---------------------------------------------------------------- 超时与重试

def test_llm_default_timeout_is_30_seconds(app, llm_settings, monkeypatch):
    ai_mod, opener, _ = _patch_llm(monkeypatch, [_ok_resp("  你好  ")])
    with app.app_context():
        text, err = ai_mod._llm_chat("sys", "user")
    assert err == "" and text == "你好"
    assert opener.calls[0]["timeout"] == 30, "默认超时须为 30s（90s 会慢于网关 60s 截断）"


def test_llm_retries_once_on_503_then_succeeds(app, llm_settings, monkeypatch):
    ai_mod, opener, sleeps = _patch_llm(monkeypatch, [_http_err(503), _ok_resp("重试成功")])
    with app.app_context():
        text, err = ai_mod._llm_chat("sys", "user")
    assert err == "" and text == "重试成功"
    assert len(opener.calls) == 2, "503 应重试 1 次"
    assert sleeps == [1.0], "退避应为 1s"


def test_llm_no_retry_on_401(app, llm_settings, monkeypatch):
    ai_mod, opener, sleeps = _patch_llm(monkeypatch, [_http_err(401)])
    with app.app_context():
        text, err = ai_mod._llm_chat("sys", "user")
    assert text is None
    assert "401" in err and "鉴权" in err
    assert len(opener.calls) == 1, "4xx 不重试"
    assert sleeps == []


def test_llm_retries_on_429_and_reports_after_second_failure(app, llm_settings, monkeypatch):
    ai_mod, opener, sleeps = _patch_llm(monkeypatch, [_http_err(429), _http_err(429)])
    with app.app_context():
        text, err = ai_mod._llm_chat("sys", "user")
    assert text is None and "429" in err and "限流" in err
    assert len(opener.calls) == 2 and sleeps == [1.0]


def test_llm_retries_on_timeout_then_reports(app, llm_settings, monkeypatch):
    ai_mod, opener, sleeps = _patch_llm(monkeypatch, [TimeoutError("timed out"), TimeoutError("timed out")])
    with app.app_context():
        text, err = ai_mod._llm_chat("sys", "user")
    assert text is None
    assert "超时" in err and "30" in err
    assert len(opener.calls) == 2 and sleeps == [1.0]


def test_llm_timeout_param_still_accepted(app, llm_settings, monkeypatch):
    """兼容调用方自定义 timeout（如外部脚本），不强制写死 30。"""
    ai_mod, opener, _ = _patch_llm(monkeypatch, [_ok_resp("x")])
    with app.app_context():
        ai_mod._llm_chat("sys", "user", timeout=12)
    assert opener.calls[0]["timeout"] == 12


# ---------------------------------------------------------------- 状态记录与失败不覆盖

def test_api_failure_preserves_existing_summary_and_records_status(app, client, llm_settings, monkeypatch):
    import api.ai as ai_mod
    slug = "ai630-fail-" + _uid()
    uid, ver, uname = _mk_super(app)
    _mk_post(app, slug, summary="旧摘要不能丢", tags="旧标签")
    tok = _auth(app, client, uid, ver)
    monkeypatch.setattr(ai_mod, "_llm_chat", lambda *a, **k: (None, "模型服务异常（HTTP 503）（已重试 1 次）"))
    try:
        r = client.post("/api/ai/summary/" + slug, json={}, headers={"X-CSRF-Token": tok})
        assert r.status_code == 502
        assert "503" in (r.get_json() or {}).get("error", "")
        with app.app_context():
            p = Post.query.filter_by(slug=slug).first()
            assert p.ai_summary == "旧摘要不能丢", "失败不得覆盖已有摘要"
            assert p.ai_tags == "旧标签", "失败不得覆盖已有标签"
            st = ai_mod.get_ai_status()
            assert st["last_err_at"], "失败应记录时间"
            assert "503" in st["last_err"]
            assert st["last_ok_at"] == "", "从未成功不应有成功时间"
    finally:
        _cleanup(app, slug, uid)


def test_api_success_uses_tolerant_parse_and_records_ok(app, client, llm_settings, monkeypatch):
    import api.ai as ai_mod
    slug = "ai630-ok-" + _uid()
    uid, ver, _ = _mk_super(app)
    _mk_post(app, slug)
    tok = _auth(app, client, uid, ver)
    monkeypatch.setattr(ai_mod, "_llm_chat",
                        lambda *a, **k: ("容错解析后的摘要正文\n**标签建议：** 技术, 博客", ""))
    try:
        r = client.post("/api/ai/summary/" + slug, json={}, headers={"X-CSRF-Token": tok})
        assert r.status_code == 200, r.get_data(as_text=True)[:200]
        d = r.get_json() or {}
        assert d.get("ok") is True
        assert d.get("summary") == "容错解析后的摘要正文"
        assert d.get("tags") == "技术, 博客"
        with app.app_context():
            p = Post.query.filter_by(slug=slug).first()
            assert p.ai_summary == "容错解析后的摘要正文"
            assert p.ai_tags == "技术, 博客"
            st = ai_mod.get_ai_status()
            assert st["last_ok_at"], "成功应记录时间"
            assert st["last_ok_post_id"] == p.id
    finally:
        _cleanup(app, slug, uid)


def test_api_only_tag_line_keeps_old_summary(app, client, llm_settings, monkeypatch):
    import api.ai as ai_mod
    slug = "ai630-empty-" + _uid()
    uid, ver, _ = _mk_super(app)
    _mk_post(app, slug, summary="旧摘要", tags="旧标签")
    tok = _auth(app, client, uid, ver)
    monkeypatch.setattr(ai_mod, "_llm_chat", lambda *a, **k: ("标签建议：孤立标签", ""))
    try:
        r = client.post("/api/ai/summary/" + slug, json={}, headers={"X-CSRF-Token": tok})
        assert r.status_code == 502
        assert r.get_json().get("error") == "模型返回为空"
        with app.app_context():
            p = Post.query.filter_by(slug=slug).first()
            assert p.ai_summary == "旧摘要" and p.ai_tags == "旧标签"
            assert ai_mod.get_ai_status()["last_err"] == "模型返回为空"
    finally:
        _cleanup(app, slug, uid)


# ---------------------------------------------------------------- 后台任务（不阻塞）

def test_admin_generate_route_submits_background_task(app, client, monkeypatch):
    import tasks
    slug = "ai630-task-" + _uid()
    uid, ver, _ = _mk_super(app)
    pid = _mk_post(app, slug)
    tok = _auth(app, client, uid, ver)
    calls = []

    def _fake_submit(name, fn, *args, **kwargs):
        calls.append((name, fn, args, kwargs))
        return "tid-g1", None

    monkeypatch.setattr(tasks, "submit", _fake_submit)
    try:
        r = client.post("/admin/ai-summary/generate/%d" % pid, headers={"X-CSRF-Token": tok})
        assert r.status_code == 302
        loc = r.headers.get("Location", "")
        assert "task=tid-g1" in loc
        assert len(calls) == 1
        name, fn, args, _ = calls[0]
        assert name == "ai-summary-%d" % pid
        assert fn is _task_generate_of()
        assert args[0] == pid
    finally:
        _cleanup(app, slug, uid)


def _task_generate_of():
    import admin.ai_summary as m
    return m._task_generate


def test_admin_batch_route_submits_background_task(app, client, monkeypatch):
    import tasks
    uid, ver, _ = _mk_super(app)
    tok = _auth(app, client, uid, ver)
    calls = []

    def _fake_submit(name, fn, *args, **kwargs):
        calls.append((name, fn, args))
        return "tid-b1", None

    monkeypatch.setattr(tasks, "submit", _fake_submit)
    try:
        r = client.post("/admin/ai-summary/batch", headers={"X-CSRF-Token": tok})
        assert r.status_code == 302
        assert "task=tid-b1" in r.headers.get("Location", "")
        name, fn, _ = calls[0]
        assert name == "ai-summary-batch"
        import admin.ai_summary as m
        assert fn is m._task_batch
    finally:
        with app.app_context():
            u = db.session.get(User, uid)
            if u:
                db.session.delete(u)
            db.session.commit()


def test_task_generate_writes_result_and_audits(app, llm_settings, monkeypatch):
    import admin.ai_summary as m
    slug = "ai630-worker-" + _uid()
    pid = _mk_post(app, slug)
    monkeypatch.setattr(m, "_llm_chat", lambda *a, **k: ("后台任务生成的摘要\n**标签建议：** 后台, 测试", ""))
    try:
        with app.app_context():
            out = m._task_generate(pid, None)
            assert out["ok"] is True and out["post_id"] == pid
            p = db.session.get(Post, pid)
            assert p.ai_summary == "后台任务生成的摘要"
            assert p.ai_tags == "后台, 测试", "后台路径也须走容错解析（加粗标签行）"
            from api.ai import get_ai_status
            assert get_ai_status()["last_ok_post_id"] == pid
    finally:
        _cleanup(app, slug, 0)


# ---------------------------------------------------------------- 页面可见与轮询

def test_ai_summary_page_shows_health_and_task_polling(app, client):
    from api.ai import record_ai_status
    tpl = pathlib.Path(__file__).resolve().parent.parent.joinpath(
        "myblog", "templates", "admin", "ai_summary.html").read_text(encoding="utf-8")
    assert "admin.task_status" in tpl, "AI 摘要页应轮询后台任务"
    assert "task_id" in tpl
    assert "上次成功" in tpl and "上次失败" in tpl, "页面应展示上次成功/失败状态"

    uid, ver, _ = _mk_super(app)
    _auth(app, client, uid, ver)
    try:
        with app.app_context():
            record_ai_status(False, "TEST-ERR-MARKER-503", 1)
        r = client.get("/admin/ai-summary")
        html = r.get_data(as_text=True)
        assert r.status_code == 200, r.status_code
        assert "TEST-ERR-MARKER-503" in html, "上次失败原因应显示在管理页"
        assert "上次失败" in html
    finally:
        with app.app_context():
            Setting.query.filter_by(key="ai_llm_status").delete()
            u = db.session.get(User, uid)
            if u:
                db.session.delete(u)
            db.session.commit()
