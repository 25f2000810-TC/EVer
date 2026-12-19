"""Add explicit user roles for administration."""

from alembic import op
import sqlalchemy as sa

revision = "0003_user_roles"
down_revision = "0002_legacy"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("role", sa.String(length=20), nullable=False, server_default="user"),
    )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.drop_column("role")
