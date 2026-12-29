"""移除微动态两张空表：`moment` / `moment_comment`（v7.5.0）

v7.2.0 把微动态 UI 撤下（`/square` 改博客圈），接口与表按「兼容旧链接」保留。
v7.5.0 复核：线上两张表都是 0 行、前后端零引用、日志只剩爬虫探测，站主确认
「一次删干净」→ 连表一起 drop。

- 先删子表 `moment_comment`（有 `moment_id` 外键），再删父表 `moment`；
- 幂等：表不存在就跳过（`create_all` 建的库 / 重复执行不报错）；
- downgrade 按原模型定义重建两张**空表**（自增 id、原列与原外键；不建索引，
  原模型也没有显式索引），可安全回滚到 v7.4.x。

Revision ID: f3b8d1c6a2e4
Revises: e7a4c9d2b8f1
Create Date: 2026-12-29 15:00:00.000000

"""
import sqlalchemy as sa
from alembic import op

revision = "f3b8d1c6a2e4"
down_revision = "e7a4c9d2b8f1"
branch_labels = None
depends_on = None


def _table_exists(name):
    bind = op.get_bind()
    if bind.dialect.name == "sqlite":
        sql = "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = :n"
    else:
        sql = "SELECT 1 FROM information_schema.tables WHERE table_name = :n"
    return bind.execute(sa.text(sql), {"n": name}).first() is not None


def upgrade():
    if _table_exists("moment_comment"):
        op.drop_table("moment_comment")
    if _table_exists("moment"):
        op.drop_table("moment")


def downgrade():
    if not _table_exists("moment"):
        op.create_table(
            "moment",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("author_id", sa.Integer(), nullable=True),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("likes", sa.Integer(), nullable=True),
            sa.ForeignKeyConstraint(["author_id"], ["user.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
    if not _table_exists("moment_comment"):
        op.create_table(
            "moment_comment",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("moment_id", sa.Integer(), nullable=False),
            sa.Column("author", sa.String(length=80), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(), nullable=True),
            sa.Column("ip", sa.String(length=64), nullable=True),
            sa.Column("region", sa.String(length=64), nullable=True),
            sa.Column("device", sa.String(length=120), nullable=True),
            sa.ForeignKeyConstraint(["moment_id"], ["moment.id"]),
            sa.PrimaryKeyConstraint("id"),
        )
