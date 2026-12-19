"""Run common backend maintenance commands from the repository root."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("lint", "test", "migrate", "seed", "format"))
    args = parser.parse_args()
    commands = {
        "lint": [
            sys.executable,
            "-m",
            "ruff",
            "check",
            "--no-cache",
            "backend/app",
            "backend/scripts",
            "backend/tests",
        ],
        "test": [sys.executable, "-m", "pytest", "-q", "backend/tests"],
        "migrate": [sys.executable, "-m", "alembic", "upgrade", "head"],
        "seed": [sys.executable, "backend/scripts/seed.py"],
        "format": [
            sys.executable,
            "-m",
            "ruff",
            "format",
            "--no-cache",
            "backend/app",
            "backend/scripts",
            "backend/tests",
        ],
    }
    return subprocess.run(commands[args.command], cwd=ROOT, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
