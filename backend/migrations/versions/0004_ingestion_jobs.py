"""Persist asynchronous ingestion job status."""

from alembic import op
import sqlalchemy as sa

revision = "0004_ingestion_jobs"
down_revision = "0003_user_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("stations", sa.Column("licence", sa.Text(), nullable=True))
    op.create_table(
        "ingestion_jobs",
        sa.Column("id", sa.String(length=32), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("sources", sa.JSON(), nullable=False),
        sa.Column("region", sa.JSON(), nullable=False),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("report", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_ingestion_jobs_status", "ingestion_jobs", ["status"])
    op.create_index("ix_ingestion_jobs_user_id", "ingestion_jobs", ["user_id"])
    op.create_index(
        "ix_ingestion_jobs_status_submitted",
        "ingestion_jobs",
        ["status", "submitted_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_ingestion_jobs_status_submitted", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_user_id", table_name="ingestion_jobs")
    op.drop_index("ix_ingestion_jobs_status", table_name="ingestion_jobs")
    op.drop_table("ingestion_jobs")
    with op.batch_alter_table("stations") as batch:
        batch.drop_column("licence")
