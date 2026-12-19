"""Reconcile columns and indexes added before Alembic was introduced."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect

revision = "0002_legacy"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def _add_column_if_missing(table: str, column: sa.Column) -> None:
    inspector = inspect(op.get_bind())
    if inspector.has_table(table) and column.name not in {c["name"] for c in inspector.get_columns(table)}:
        op.add_column(table, column)


def _add_index_if_missing(table: str, name: str, columns: list[str]) -> None:
    inspector = inspect(op.get_bind())
    existing = {index["name"] for index in inspector.get_indexes(table)}
    if name not in existing:
        op.create_index(name, table, columns)


def upgrade() -> None:
    for table, columns in (
        (
            "ev_dealers",
            (
                ("retrieved_at", sa.DateTime(timezone=True)),
                ("licence", sa.Text()),
                ("attribution", sa.Text()),
            ),
        ),
        (
            "ev_government_sources",
            (
                ("source_name", sa.String(length=120)),
                ("verification_status", sa.String(length=30)),
                ("last_updated", sa.DateTime(timezone=True)),
                ("licence", sa.Text()),
                ("attribution", sa.Text()),
            ),
        ),
        (
            "ev_manufacturers",
            (
                ("source_name", sa.String(length=120)),
                ("verification_status", sa.String(length=30)),
                ("last_updated", sa.DateTime(timezone=True)),
                ("retrieved_at", sa.DateTime(timezone=True)),
            ),
        ),
    ):
        for name, column_type in columns:
            _add_column_if_missing(table, sa.Column(name, column_type, nullable=True))

    _add_column_if_missing("vehicles", sa.Column("segment", sa.String(length=30), nullable=True))

    for name, column_type in (
        ("address", sa.Text()),
        ("charging_type", sa.String(length=10)),
        ("connector_count", sa.Integer()),
        ("operating_hours", sa.Text()),
        ("access", sa.String(length=20)),
        ("source_url", sa.Text()),
        ("verification_status", sa.String(length=30)),
        ("source_name", sa.String(length=120)),
        ("retrieved_at", sa.DateTime(timezone=True)),
    ):
        _add_column_if_missing("stations", sa.Column(name, column_type, nullable=True))

    for name, column_type in (
        ("segment", sa.String(length=30)),
        ("state_available", sa.JSON()),
        ("city_available", sa.JSON()),
        ("source_name", sa.String(length=120)),
        ("verification_status", sa.String(length=30)),
        ("attribution", sa.Text()),
    ):
        _add_column_if_missing("vehicle_catalog", sa.Column(name, column_type, nullable=True))

    for table, name, columns in (
        ("stations", "ix_stations_state_city", ["state", "city"]),
        ("stations", "ix_stations_operator", ["operator"]),
        ("vehicle_catalog", "ix_vehicle_catalog_manufacturer_category", ["manufacturer", "category"]),
        ("vehicle_catalog", "ix_vehicle_catalog_segment", ["segment"]),
    ):
        if inspect(op.get_bind()).has_table(table):
            _add_index_if_missing(table, name, columns)


def downgrade() -> None:
    # Compatibility columns are intentionally retained when reverting code.
    for table, name in (
        ("vehicle_catalog", "ix_vehicle_catalog_segment"),
        ("vehicle_catalog", "ix_vehicle_catalog_manufacturer_category"),
        ("stations", "ix_stations_operator"),
        ("stations", "ix_stations_state_city"),
    ):
        if inspect(op.get_bind()).has_table(table):
            indexes = {index["name"] for index in inspect(op.get_bind()).get_indexes(table)}
            if name in indexes:
                op.drop_index(name, table_name=table)
