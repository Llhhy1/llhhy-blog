"""极简写作页（/admin/write，v6.2.0）守卫。

背景：站主反馈「写文章太繁琐、没写作欲望」。实查 `admin/edit_post.html`：770 行、
55 个表单控件、17 个字段（标题/摘要/分类/系列/标签/SEO×2/语言/译文组/封面/正文/
立即发布/置顶/定时/隐私/打赏×2）全部平铺默认展开；新建无云端自动保存、无粘贴/拖拽
上传、保存后跳走。本页把「写」还原为「一个大框 + 发布」，其余字段进 <details> 折叠,
并默认自动推导；现有字段与后端 `create_post_core` 全保留。

本文件守住八条：
1. 纯函数推导：首行当标题、去 Markdown 的摘要、首个图片 URL 提取。
2. GET /admin/write 200：大框（name=content）、可选标题、<details> 高级折叠里保留高级字段。
3. 只给 content 就能发：自动 title/summary/slug、默认发布、302 回 /admin/write?ok=（留页连续写）。
4. 显式 title 优先；空正文拒发。
5. 高级字段照常落库（标签/SEO/语言）。
6. 权限分层与 new_post 一致：普通用户可发，但 is_pinned/is_private/reward 一律忽略。
7. 发布流程不调用 AI（`_llm_chat` 被替换成抛错也必须成功）。
8. 后台导航与仪表盘有「随手写」入口；模板含粘贴/拖拽上传与本地草稿逻辑。
"""
import pathlib
import secrets
import uuid

from admin.quick_write import derive_title, derive_excerpt, extract_first_image
from models import db, Post, User, ROLE_SUPER, ROLE_ADMIN, ROLE_USER
from utils import _sign_csrf

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "myblog"


def _uid():
    return uuid.uuid4().hex[:12]


def _mkuser(role=ROLE_SUPER):
    u = User(username="qw-" + _uid(), email="qw-%s@test.local" % _uid())
    u.set_password("test-pass")
    u.role = role
    u.must_change_password = False
    db.session.add(u)
    db.session.commit()
    return u


def _auth(client, user_id):
    raw = secrets.token_hex(24)
    tok = raw + "." + _sign_csrf(raw)
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["csrf_token"] = tok
    return tok


def _cleanup(pids=(), uids=()):
    Post.query.filter(Post.id.in_(list(pids))).delete(synchronize_session=False)
    for u in uids:
        usr = db.session.get(User, u)
        if usr:
            db.session.delete(usr)
    db.session.commit()


# ---------------------------------------------------------------- 纯函数推导

def test_derive_title_from_first_line():
    """标题缺省：取正文首个非空行，去掉 Markdown 前缀，截断到 30 字。"""
    assert derive_title("# 我的标题\n\n正文") == "我的标题"
    assert derive_title("\n\n   \n第一行就是标题\n第二行") == "第一行就是标题"
    assert derive_title("> 引用标题\n正文") == "引用标题"
    assert derive_title("- 列表项标题\n正文") == "列表项标题"
    long = derive_title("字" * 80)
    assert 0 < len(long) <= 30, f"应截断到 30 字，实际 {len(long)}"
    assert derive_title("") == "" and derive_title("   \n  ") == ""


def test_derive_excerpt_is_plain_text():
    """摘要自动推导：去 Markdown 标记/图片 URL，纯文本 ≤120 字。"""
    c = "# 标题\n\n**加粗**文字和[链接文字](https://x.com/a)以及![图](https://x/a.png)\n\n第二段"
    e = derive_excerpt(c, 120)
    assert e
    assert len(e) <= 120
    assert "**" not in e, "Markdown 粗体标记不应留在摘要里"
    assert "https://x.com" not in e and "https://x/a.png" not in e, "URL 不应进摘要"
    assert "加粗" in e and "链接文字" in e, "正文文字应保留"
    assert derive_excerpt("   ") == ""


def test_extract_first_image():
    """封面自动推导：取正文首个图片（Markdown 语法或 img 标签）。"""
    md = "文字\n\n![封面](https://cdn.example.com/a.png)\n\n![第二](https://cdn.example.com/b.png)"
    assert extract_first_image(md) == "https://cdn.example.com/a.png"
    html = '文字 <img src="https://cdn.example.com/x.jpg" alt="x"> 后文'
    assert extract_first_image(html) == "https://cdn.example.com/x.jpg"
    assert extract_first_image("没有图片") == ""
    assert extract_first_image("") == ""


def test_extract_first_image_rejects_unsafe_scheme():
    """自动推导的封面不接受 javascript:/data: 类 URL，跳到下一个合法图。"""
    bad = "![x](javascript:alert(1))"
    assert extract_first_image(bad) == ""
    mixed = "![x](javascript:alert(1))\n\n![安全](https://cdn.example.com/ok.png)"
    assert extract_first_image(mixed) == "https://cdn.example.com/ok.png"
    assert extract_first_image('<img src="data:image/svg+xml,<svg onload=alert(1)>">') == ""


def test_pathological_input_is_linear_not_redos():
    r"""CodeQL ReDoS 守卫（v6.2.0 补丁）：大量未闭合标记的病态正文必须线性完成推导。

    旧实现用 !\[[^\]]*\]\(...、\[([^\]]*)\]\(...、<[^>]+> 等正则处理用户输入，
    大量 "![x](" / "[" / "<" 未闭合时会平方级回溯（实测 6k 重复已 >1s）。
    """
    import time

    evil = ("![x](" * 6000) + ("[" * 6000) + ("<" * 6000) + ("<img" * 2000)
    t0 = time.perf_counter()
    derive_title(evil)
    derive_excerpt(evil)
    extract_first_image(evil)
    dt = time.perf_counter() - t0
    assert dt < 0.5, f"病态输入耗时 {dt:.2f}s，疑似回溯正则 ReDoS"


# ---------------------------------------------------------------- 页面渲染

def test_page_renders_with_collapsed_advanced(app, client):
    """/admin/write 200；大框 + 标题可选 + <details> 折叠且高级字段一个不少。"""
    with app.app_context():
        u = _mkuser()
        try:
            _auth(client, u.id)
            r = client.get("/admin/write")
            html = r.get_data(as_text=True)
            assert r.status_code == 200, r.status_code
            assert 'name="content"' in html, "缺少正文框"
            assert 'name="title"' in html, "缺少可选标题"
            assert "<details" in html, "高级字段应折叠在 <details> 里"
            # 现有 17 字段不能被砍：高级区仍要出现
            for field in ('name="summary"', 'name="category_id"', 'name="series_id"',
                          'name="tags"', 'name="seo_description"', 'name="seo_keywords"',
                          'name="lang"', 'name="translation_group"', 'name="cover"',
                          'name="scheduled_at"', 'name="published"'):
                assert field in html, f"高级字段缺失：{field}"
            assert 'name="is_pinned"' in html and 'name="is_private"' in html, "权限字段缺失"
        finally:
            _cleanup([], [u.id])


# ---------------------------------------------------------------- 发布行为

def test_content_only_creates_published_post(app, client):
    """只填正文即可发布：title 自动取首行、summary 自动、默认发布、留在本页。"""
    with app.app_context():
        u = _mkuser()
        before = Post.query.count()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write",
                            data={"csrf_token": tok,
                                  "content": "这是随手写的第一行标题\n\n这是正文第二段。"})
            assert r.status_code == 302, r.status_code
            loc = r.headers.get("Location", "")
            assert "/admin/write" in loc, f"发布后应留在 /admin/write，实际 {loc}"
            assert "ok=" in loc, "应带 ok=<post_id> 供页面显示已发布"
            assert Post.query.count() == before + 1
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.title == "这是随手写的第一行标题"
            assert p.published is True
            assert p.in_trash is False
            assert p.summary and p.summary.strip(), "摘要应自动推导"
            assert p.slug, "slug 应由现有模板生成"
            assert p.word_count and p.word_count > 0
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_explicit_title_wins(app, client):
    with app.app_context():
        u = _mkuser()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write",
                            data={"csrf_token": tok, "title": "我起好的标题",
                                  "content": "首行不是标题"})
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.title == "我起好的标题"
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_empty_content_rejected(app, client):
    """空正文不发，不新建文章，给出提示。"""
    with app.app_context():
        u = _mkuser()
        before = Post.query.count()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={"csrf_token": tok, "content": "   \n  "})
            assert r.status_code in (200, 302)
            assert Post.query.count() == before, "空正文不应创建文章"
            r2 = client.get("/admin/write")
            assert "写点什么" in r2.get_data(as_text=True), "应提示写点什么"
        finally:
            _cleanup([], [u.id])


def test_advanced_fields_still_persist(app, client):
    """折叠不等于砍掉：标签/SEO/语言/封面仍照常落库。"""
    with app.app_context():
        u = _mkuser()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={
                "csrf_token": tok, "content": "高级字段测试正文",
                "tags": "技术, 生活", "seo_description": "SEO 描述内容",
                "seo_keywords": "kw1,kw2", "lang": "en",
                "cover": "https://cdn.example.com/c.png",
            })
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert {t.name for t in p.tags} >= {"技术", "生活"}
            assert p.seo_description == "SEO 描述内容"
            assert p.seo_keywords == "kw1,kw2"
            assert p.lang == "en"
            assert p.cover == "https://cdn.example.com/c.png"
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_cover_auto_from_first_image(app, client):
    """封面留空时自动取正文首图。"""
    with app.app_context():
        u = _mkuser()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={
                "csrf_token": tok,
                "content": "标题行\n\n![图](https://cdn.example.com/first.png)\n\n正文",
            })
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.cover == "https://cdn.example.com/first.png"
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


# ---------------------------------------------------------------- 权限分层

def test_normal_user_can_publish_but_super_fields_ignored(app, client):
    """普通用户与 new_post 同权限：可发，但置顶/隐私/打赏一律忽略。"""
    with app.app_context():
        u = _mkuser(role=ROLE_USER)
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={
                "csrf_token": tok, "content": "普通用户的随手写",
                "is_pinned": "on", "is_private": "on", "reward_enabled": "on",
            })
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.author_id == u.id
            assert p.published is True
            assert p.is_pinned is False, "普通用户不得置顶"
            assert p.is_private is False, "普通用户不得设隐私"
            assert p.reward_enabled is False, "普通用户不得开打赏"
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_super_can_use_advanced_flags(app, client):
    """超管的置顶/隐私/打赏在折叠区里仍生效。"""
    with app.app_context():
        u = _mkuser(role=ROLE_SUPER)
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={
                "csrf_token": tok, "content": "超管的随手写",
                "is_pinned": "on", "is_private": "on", "reward_enabled": "on",
            })
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.is_pinned is True and p.is_private is True and p.reward_enabled is True
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_ok_banner_only_for_author_or_admin(app, client):
    """ok=<id> 横幅只对作者本人或管理员（is_admin_role）显示；普通用户带别人的 ok 不得泄露标题/编辑链接。"""
    with app.app_context():
        author = _mkuser(role=ROLE_USER)
        other = _mkuser(role=ROLE_USER)
        admin = _mkuser(role=ROLE_ADMIN)
        try:
            tok = _auth(client, author.id)
            r = client.post("/admin/write", data={"csrf_token": tok, "content": "仅作者与管理员可见的标题\n\n正文"})
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            # 其他普通用户带别人的 ok=：不得出现横幅（标题 / 编辑链接都不行）
            # 先清掉上一请求的 flash（同一测试 client 的 session 残留，非代码问题）
            _auth(client, other.id)
            with client.session_transaction() as sess:
                sess.pop("_flashes", None)
            html_other = client.get("/admin/write?ok=%d" % p.id).get_data(as_text=True)
            assert "仅作者与管理员可见的标题" not in html_other, "普通用户带他人 ok 泄露了标题"
            assert ("/admin/post/%d/edit" % p.id) not in html_other, "普通用户带他人 ok 泄露了编辑链接"
            # 管理员（is_admin_role）可看
            _auth(client, admin.id)
            with client.session_transaction() as sess:
                sess.pop("_flashes", None)
            html_admin = client.get("/admin/write?ok=%d" % p.id).get_data(as_text=True)
            assert "仅作者与管理员可见的标题" in html_admin, "管理员应能看到 ok 横幅"
        finally:
            _cleanup([], [author.id, other.id, admin.id])

# ---------------------------------------------------------------- AI 独立性

def test_publish_never_calls_ai(app, client, monkeypatch):
    """AI 挂了也必须能发：把 _llm_chat 换成必抛错，发布仍成功。"""
    import api.ai as ai_mod

    def _boom(*a, **kw):
        raise AssertionError("发布流程不应调用 AI")

    monkeypatch.setattr(ai_mod, "_llm_chat", _boom)
    with app.app_context():
        u = _mkuser()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write", data={"csrf_token": tok,
                                                  "content": "无 AI 也能发布"})
            assert r.status_code == 302
            p = Post.query.order_by(Post.id.desc()).first()
            assert p.title == "无 AI 也能发布"
            assert p.ai_summary in (None, ""), "发布流程不写 AI 摘要"
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


# ---------------------------------------------------------------- 页面细节与入口

def test_ok_banner_and_continue_writing(app, client):
    """带 ok 回页：显示已发布与查看/编辑链接，表单回到空白可继续写。"""
    with app.app_context():
        u = _mkuser()
        try:
            tok = _auth(client, u.id)
            r = client.post("/admin/write",
                            data={"csrf_token": tok, "content": "第一篇\n\n正文"})
            assert r.status_code == 302
            loc = r.headers["Location"]
            p = Post.query.order_by(Post.id.desc()).first()
            r2 = client.get(loc)
            html = r2.get_data(as_text=True)
            assert r2.status_code == 200
            assert "已发布" in html
            assert f"/admin/post/{p.id}/edit" in html, "应给编辑链接"
            assert 'name="content"' in html and "</textarea>" in html
            _cleanup([p.id], [u.id])
        finally:
            _cleanup([], [u.id])


def test_template_has_paste_drop_and_local_draft():
    """模板含粘贴/拖拽上传监听与本地草稿 key（新建页不丢稿）。"""
    tpl = (SRC / "templates" / "admin" / "write.html").read_text(encoding="utf-8")
    tpl += (SRC / "static" / "admin-write.js").read_text(encoding="utf-8")
    assert "paste" in tpl, "缺少粘贴图片监听"
    assert "drop" in tpl, "缺少拖拽图片监听"
    assert "draft:llhhy:quick" in tpl, "缺少本地草稿 key"
    assert "/admin/upload" in tpl or "upload-btn" in tpl, "缺少上传入口"


def test_entry_links_exist():
    """导航与仪表盘都有「随手写」入口，且指向 admin.quick_write。"""
    base = (SRC / "templates" / "admin" / "base.html").read_text(encoding="utf-8")
    dash = (SRC / "templates" / "admin" / "dashboard.html").read_text(encoding="utf-8")
    assert "admin.quick_write" in base, "侧栏/顶栏缺少随手写入口"
    assert "随手写" in base
    assert "admin.quick_write" in dash, "仪表盘缺少随手写入口"
    assert "随手写" in dash
    init = (SRC / "admin" / "__init__.py").read_text(encoding="utf-8")
    assert "from . import quick_write" in init, "新模块必须在 admin/__init__.py 显式导入"
