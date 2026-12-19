import json
import os
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(__file__).resolve().parent / "data"
load_dotenv(BACKEND_DIR / ".env")
load_dotenv(ROOT / ".env")
CONFIG_PATH = DATA_DIR / "cost_config.json"

def load_config():
    return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))


def save_config(value):
    CONFIG_PATH.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def cors_origins():
    raw = os.getenv("CORS_ORIGINS")
    if raw is None or not raw.strip():
        return []
    return [item.strip() for item in raw.split(",") if item.strip()]


JWT_SECRET = os.getenv("JWT_SECRET", "dev-only-evision-secret-change-me")
JWT_ALGORITHM = "HS256"
TOKEN_MINUTES = 60 * 24
FRONTEND_DIST = ROOT / "frontend" / "dist"
