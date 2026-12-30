# -*- coding: utf-8 -*-
"""v7.5.0 · 微动态兼容层彻底移除守卫。

背景：v7.2.0 撤下微动态 UI 时保留了接口 / 后台 / 表（「兼容旧链接」）。v7.5.0 复核：
`moment` 与 `moment_comment` 两张表均为 0 行、前后端零引用、访问日志只剩爬虫与探测
→ 站主确认「一次删干净」。

本文件钉住：
1. 7 条路由全部从 `url_map` 消失，且公开请求 404；同模块的邻居接口仍在；
2. 后台 `moments.py` / 两个模板 / `admin/__init__.py` 的导入全删；
3. 模型与序列化器无 `Moment`/`MomentComment`/`_moment`/`_mcomment`；
4. 迁移链 head 为 `f3b8d1c6a2e4`（down_revision `e7a4c9d2b8f1`），upgrade drop 两表、downgrade 重建；
5. `API.md` 不再收录这 7 条、计数同步（共 173 条 / 社交 4 条 / mobile 71 条）。

变异验证（改任一处必须变红）：
- 在 social.py 加回 `/api/moments` 路由；
- 恢复 `myblog/templates/admin/moments.html` 空壳文件；
- 迁移里把 `drop_table("moment")` 改成别的表名；
- 把 API.md 的「共 **173 条**」改回 180。
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MYBLOG = ROOT / "myblog"
MIG = MYBLOG / "migrations" / "versions" / "f3b8d1c6a2e4_drop_moment_tables.py"

GONE_RULES = [
    "/api/moments",
    "/api/moment",
    "/api/moment/<int:mid>/like",
    "/api/moment/<int:mid>/comment",
    "/api/mobile/moments",
    "/api/mobile/moment",
    "/api/mobile/moment/<int:mid>/delete",
]


def _read(p):
    return Path(p).read_text(encoding="utf-8")


def test_七条路由全部从路由表消失(app):
    rules = {str(r.rule) for r in app.url_map.iter_rules()}
    for path in GONE_RULES:
        assert path not in rules, "微动态路由仍注册：" + path
    # 邻居接口仍在（确认删的是微动态，不是把 social / mobile 整块删掉）
    for keep in ("/api/feed/circle", "/api/social-accounts", "/api/mobile/overview"):
        assert keep in rules, "连带误删了邻居路由：" + keep


def test_公开请求得到404(client):
    assert client.get("/api/moments").status_code == 404
    assert client.get("/api/mobile/moments").status_code == 404


def test_后台幽灵文件与导入已删():
    assert not (MYBLOG / "admin" / "moments.py").exists(), "admin/moments.py 仍存在"
    assert not (MYBLOG / "templates" / "admin" / "moments.html").exists()
    assert not (MYBLOG / "templates" / "admin" / "moment_edit.html").exists()
    assert "import moments" not in _read(MYBLOG / "admin" / "__init__.py")
    assert "admin.moments" not in _read(MYBLOG / "templates" / "admin" / "base.html")


def test_模型与序列化器已删():
    import models
    import api.common as common

    assert not hasattr(models, "Moment"), "models.Moment 仍存在"
    assert not hasattr(models, "MomentComment"), "models.MomentComment 仍存在"
    assert not hasattr(common, "_moment"), "common._moment 仍存在"
    assert not hasattr(common, "_mcomment"), "common._mcomment 仍存在"
    src = _read(MYBLOG / "models.py")
    assert "class Moment(db.Model)" not in src and "class MomentComment(db.Model)" not in src


def test_源码无残留路由定义():
    social = _read(MYBLOG / "api" / "social.py")
    mobile = _read(MYBLOG / "api" / "mobile.py")
    assert '"/moments"' not in social and '"/moment"' not in social
    assert '"/moment/' not in social
    assert "Moment" not in mobile and "_moment_json" not in mobile
    assert '"/mobile/moment' not in mobile


def test_迁移文件存在且drop两张表():
    assert MIG.exists(), "缺少 v7.5.0 迁移文件"
    src = _read(MIG)
    assert 'revision = "f3b8d1c6a2e4"' in src
    assert 'down_revision = "e7a4c9d2b8f1"' in src
    assert 'op.drop_table("moment_comment")' in src, "upgrade 必须 drop moment_comment"
    assert 'op.drop_table("moment")' in src, "upgrade 必须 drop moment"
    assert 'op.create_table(\n            "moment"' in src or 'op.create_table("moment"' in src, \
        "downgrade 需能重建 moment 表"
    assert 'op.create_table(\n            "moment_comment"' in src or \
        'op.create_table("moment_comment"' in src, "downgrade 需能重建 moment_comment 表"
    # v7.9.0：f3b8d1c6a2e4 之后新增 a9c4e7b1d2f3（post.update_note），head 已前移；
    # 这里校验迁移链不断：新 head 的 down_revision 仍是 f3b8d1c6a2e4。
    nxt = MIG.parent / "a9c4e7b1d2f3_post_update_note.py"
    assert nxt.exists() and 'down_revision = "f3b8d1c6a2e4"' in _read(nxt), \
        "v7.9.0 迁移必须接在 f3b8d1c6a2e4 之后"
    later = [
        p.name for p in MIG.parent.glob("*.py")
        if p.name not in (MIG.name, nxt.name) and "a9c4e7b1d2f3" in _read(p)
    ]
    assert not later, "a9c4e7b1d2f3 之后还有迁移，head 断言需更新：%s" % later


def test_API文档已删条目且计数同步():
    md = _read(MYBLOG / "API.md")
    for head in (
        "### `GET /api/moments`",
        "### `POST /api/moment`",
        "### `POST /api/moment/<int:mid>/like`",
        "### `POST /api/moment/<int:mid>/comment`",
        "### `GET /api/mobile/moments`",
        "### `POST /api/mobile/moment`",
        "### `POST /api/mobile/moment/<int:mid>/delete`",
    ):
        assert head not in md, "API.md 仍收录：" + head
    assert "共 **177 条**" in md, "API.md 接口总数未同步为 177"
    assert "社交广场 /social](#社交广场-social)（2 条）" in md
    assert "移动端管理 /mobile](#移动端管理-mobile)（71 条）" in md
    assert "本模块共 **71 条**接口（`myblog/api/mobile.py` 63 条" in md
    assert "/api/moments`、/api/guestbook" not in md, "分页举例里仍提 /api/moments"
