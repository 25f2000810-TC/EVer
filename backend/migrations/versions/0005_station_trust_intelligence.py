"""Add auditable community reports and station verification history."""

from alembic import op
import sqlalchemy as sa

revision = "0005_station_trust"
down_revision = "0004_ingestion_jobs"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "station_reports",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("station_id", sa.String(length=80), sa.ForeignKey("stations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reporter_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
        sa.Column("report_category", sa.String(length=40), nullable=False),
        sa.Column("reported_status", sa.String(length=40), nullable=False),
        sa.Column("connector_types", sa.JSON(), nullable=False),
        sa.Column("description", sa.String(length=500), nullable=True),
        sa.Column("evidence_url", sa.Text(), nullable=True),
        sa.Column("review_status", sa.String(length=20), nullable=False, server_default="pending"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_station_reports_station_id", "station_reports", ["station_id"])
    op.create_index("ix_station_reports_station_created", "station_reports", ["station_id", "created_at"])
    op.create_index("ix_station_reports_reporter_created", "station_reports", ["reporter_id", "created_at"])
    op.create_table(
        "station_verifications",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("station_id", sa.String(length=80), sa.ForeignKey("stations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("verification_source", sa.String(length=80), nullable=False),
        sa.Column("verification_result", sa.String(length=40), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expiry_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("verifier_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True),
    )
    op.create_index("ix_station_verifications_station_id", "station_verifications", ["station_id"])
    op.create_index("ix_station_verifications_station_verified", "station_verifications", ["station_id", "verified_at"])


def downgrade() -> None:
    op.drop_index("ix_station_verifications_station_verified", table_name="station_verifications")
    op.drop_index("ix_station_verifications_station_id", table_name="station_verifications")
    op.drop_table("station_verifications")
    op.drop_index("ix_station_reports_reporter_created", table_name="station_reports")
    op.drop_index("ix_station_reports_station_created", table_name="station_reports")
    op.drop_index("ix_station_reports_station_id", table_name="station_reports")
    op.drop_table("station_reports")
