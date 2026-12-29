"""读者动作台账表 `reader_action`（v7.4.0）

v7.4.0 补齐「主动互动」闭环时新增：收藏（跨设备）、文章点赞按读者去重、
评论表情回应按读者去重，三者共用一张动作表。

⚠️ **为什么允许加表**：项目纪律是「能不改表就不改表，能用 log_audit 就不加字段」。
这里需要的是「每个读者 × 每种动作 × 每个目标」的唯一状态，且要被高频读写、
按身份聚合；`log_audit` 是后台操作审计日志，没有读者维度；`point_log` 是带分值的
积分流水（按天去重、2 年清理），语义不同。表只有 6 列，不修改任何既有表。

保持幂等：全新库由 `db.create_all()` 已按模型建好同名表，迁移不能重复创建。

Revision ID: e7a4c9d2b8f1
Revises: b7c2e91a4d63
Create Date: 2026-12-29 12:30:00.000000

"""
import sqlalchemy as sa
from alembic import op

revision = "e7a4c9d2b8f1"
down_revision = "b7c2e91a4d63"
branch_labels = None
depends_on = None


def _table_exists(name):
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        sql = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = :n"
    else:
        sql = "SELECT 1 FROM information_schema.tables WHERE table_name = :n"
    return bind.execute(sa.text(sql), {"n": name}).first() is not None


def _index_exists(name):
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        sql = "SELECT 1 FROM sqlite_master WHERE type = 'index' AND name = :n"
    else:
        sql = "SELECT 1 FROM pg_indexes WHERE indexname = :n"
    return bind.execute(sa.text(sql), {"n": name}).first() is not None


def upgrade():
    if not _table_exists("reader_action"):
        op.create_table(
            "reader_action",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("reader_id", sa.Integer(), nullable=False),
            sa.Column("kind", sa.String(length=20), nullable=False),
            sa.Column("target_id", sa.Integer(), nullable=False),
            sa.Column("extra", sa.String(length=40), nullable=False, server_default=""),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.ForeignKeyConstraint(["reader_id"], ["reader.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    # 唯一索引（去重的根基）：SQLite 上 create_table 里的 index=True 会自动建索引，
    # 但显式检查一次，保证「已 create_all 的库」和「迁移建的库」结构一致。
    if not _index_exists("ix_reader_action_reader_id"):
        op.create_index("ix_reader_action_reader_id", "reader_action", ["reader_id"],
                        unique=False)
    if not _index_exists("ix_reader_action_kind_target"):
        op.create_index("ix_reader_action_kind_target", "reader_action", ["kind", "target_id"],
                        unique=False)
    if not _index_exists("uq_reader_action"):
        op.create_index("uq_reader_action", "reader_action",
                        ["reader_id", "kind", "target_id", "extra"], unique=True)


def downgrade():
    if _index_exists("uq_reader_action"):
        op.drop_index("uq_reader_action", table_name="reader_action")
    if _index_exists("ix_reader_action_kind_target"):
        op.drop_index("ix_reader_action_kind_target", table_name="reader_action")
    if _index_exists("ix_reader_action_reader_id"):
        op.drop_index("ix_reader_action_reader_id", table_name="reader_action")
    if _table_exists("reader_action"):
        op.drop_table("reader_action")
