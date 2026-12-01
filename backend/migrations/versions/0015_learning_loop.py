"""Worked solutions and levels in drills, spaced review of mistakes, privacy consent."""

import sqlalchemy as sa
from alembic import op

revision = "0015"
down_revision = "0014"
branch_labels = None
depends_on = None


def columns(bind, table):
    return {c["name"] for c in sa.inspect(bind).get_columns(table)}


def upgrade():
    bind = op.get_bind()
    # Development databases may already have the new schema through create_all.
    if "misses" in columns(bind, "practice_tasks"):
        return
    with op.batch_alter_table("practice_tasks") as batch:
        batch.add_column(sa.Column("misses", sa.Integer(), nullable=False, server_default="0"))
        batch.add_column(sa.Column("level", sa.String(1), nullable=True))
        batch.add_column(sa.Column("revealed_at", sa.DateTime(timezone=True), nullable=True))
    with op.batch_alter_table("users") as batch:
        batch.add_column(sa.Column("consent_at", sa.DateTime(timezone=True), nullable=True))
        batch.add_column(sa.Column("consent_by", sa.String(10), nullable=True))
        batch.add_column(sa.Column("consent_version", sa.String(10), nullable=True))
    op.create_table(
        "review_items",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "student_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("topic", sa.String(20), nullable=False),
        sa.Column("level", sa.String(1), nullable=True),
        sa.Column("stage", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("due_on", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("done_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_review_items_student_id", "review_items", ["student_id"])


def downgrade():
    op.drop_index("ix_review_items_student_id", "review_items")
    op.drop_table("review_items")
    with op.batch_alter_table("users") as batch:
        batch.drop_column("consent_version")
        batch.drop_column("consent_by")
        batch.drop_column("consent_at")
    with op.batch_alter_table("practice_tasks") as batch:
        batch.drop_column("revealed_at")
        batch.drop_column("level")
        batch.drop_column("misses")
