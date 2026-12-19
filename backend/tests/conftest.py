import atexit
import os
import shutil
import tempfile
from pathlib import Path

TMP_DIR = tempfile.mkdtemp(prefix="ever_test_")
os.environ["EVER_DATABASE_URL"] = f"sqlite:///{(Path(TMP_DIR) / 'test.db').as_posix()}"
os.environ["APP_ENV"] = "test"
os.environ.setdefault("JWT_SECRET", "test-secret")
atexit.register(lambda: shutil.rmtree(TMP_DIR, ignore_errors=True))
