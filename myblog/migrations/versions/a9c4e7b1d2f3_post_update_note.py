"""文章更新标记：`post.update_note` 列 + 重置被阅读量污染的 `updated_at`（v7.9.0）

背景：`Post.updated_at` 原本带 `onupdate=utcnow`，而文章详情页每次「真实阅读」
都会 `p.views += 1; db.session.commit()` —— 任何 UPDATE 都会刷新 updated_at，
于是 sitemap lastmod / JSON-LD dateModified / 后台「更新时间」拿到的其实是
「最后一次被阅读的时间」。v7.9.0 做文章「更新于」标记时去掉 onupdate，改为
只在正文/标题真正改动时显式写入，并新增 `update_note`（更新说明）。

迁移做两件事：
1. `post` 表加 `update_note` 列（String(300)，server_default ''，幂等检查列是否存在）；
2. 把存量行的 `updated_at` 重置回 `created_at`：历史值已被阅读量污染、无法区分
   真实编辑，保留只会让每篇旧文都显示一个假的「更新于」。此后只有新发生的
   真实编辑才会刷新它。

Revision ID: a9c4e7b1d2f3
Revises: f3b8d1c6a2e4
Create Date: 2026-12-30 17:30:00.000000

"""
import sqlalchemy as sa
from alembic import op

revision = "a9c4e7b1d2f3"
down_revision = "f3b8d1c6a2e4"
branch_labels = None
depends_on = None


def _column_exists(table, column):
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        sql = "SELECT 1 FROM pragma_table_info(:t) WHERE name = :c"
        return bind.execute(sa.text(sql), {"t": table, "c": column}).first() is not None
    sql = ("SELECT 1 FROM information_schema.columns "
           "WHERE table_name = :t AND column_name = :c")
    return bind.execute(sa.text(sql), {"t": table, "c": column}).first() is not None


def upgrade():
    if not _column_exists("post", "update_note"):
        op.add_column("post", sa.Column("update_note", sa.String(length=300),
                                        nullable=True, server_default=""))
    # 存量 updated_at 已被阅读量更新污染（无法分辨真实编辑）→ 统一回到发布时间
    op.execute(sa.text(
        "UPDATE post SET updated_at = created_at "
        "WHERE created_at IS NOT NULL AND (updated_at IS NULL OR updated_at > created_at)"
    ))


def downgrade():
    if _column_exists("post", "update_note"):
        with op.batch_alter_table("post") as batch:
            batch.drop_column("update_note")
    # 数据归一不可逆（旧 updated_at 已被污染，没有恢复价值），仅回滚结构
