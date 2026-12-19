"""Apply the bundled baseline/demo dataset to the configured database."""

import argparse
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))

from app.config import settings  # noqa: E402
from app.db import SessionLocal  # noqa: E402
from app.migrations import upgrade_schema  # noqa: E402
from app.services import seed_all  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reset", action="store_true", help="replace the seeded demo records")
    parser.add_argument(
        "--allow-production",
        action="store_true",
        help="required acknowledgement before seeding a production database",
    )
    args = parser.parse_args()
    if settings.app_env == "production" and not args.allow_production:
        parser.error("production seeding requires --allow-production")

    upgrade_schema()
    with SessionLocal() as db:
        result = seed_all(db, reset=args.reset)
    print(f"Seeded baseline data: {result}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
