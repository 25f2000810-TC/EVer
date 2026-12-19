"""Alembic migration bootstrap for new and pre-Alembic local databases."""

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect

from .config import ROOT
from .db import engine


def upgrade_schema() -> None:
    config = Config(str(ROOT / "alembic.ini"))
    # Resolve paths from the repository root so the app works from any directory.
    config.set_main_option("script_location", str(ROOT / "backend" / "migrations"))
    config.set_main_option("prepend_sys_path", str(ROOT / "backend"))
    inspector = inspect(engine)

    # Existing installs were created before Alembic. Treat their current schema as
    # the initial baseline, then let the additive legacy migration reconcile it.
    if inspector.has_table("users") and not inspector.has_table("alembic_version"):
        command.stamp(config, "0001_initial")

    command.upgrade(config, "head")
