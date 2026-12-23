"""Paths and settings. Values in .env (or real environment variables) override the defaults.

Database selection, in order:
1. DATABASE_URL, if set (MySQL or any SQLAlchemy URL).
2. On Vercel, or when the local database has not been built yet, the committed
   read-only snapshot in data/snapshot/churn.db.
3. Otherwise the local, writable SQLite file data/churn.db built by run_pipeline.py.
"""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

RAW_CSV = ROOT / "data" / "raw" / "WA_Fn-UseC_-Telco-Customer-Churn.csv"
CLEAN_CSV = ROOT / "data" / "processed" / "telco_churn_clean.csv"
LOCAL_DB = ROOT / "data" / "churn.db"
SNAPSHOT_DB = ROOT / "data" / "snapshot" / "churn.db"

DEFAULT_DATABASE_URL = f"sqlite:///{LOCAL_DB.as_posix()}"


def sqlite_url(path: Path, read_only: bool = False) -> str:
    """SQLAlchemy URL for a SQLite file. Read-only URLs open the file with
    mode=ro&immutable=1, so SQLite never tries to write a journal or lock file
    (the Vercel filesystem is read-only)."""
    if not read_only:
        return f"sqlite:///{path.as_posix()}"
    return f"sqlite:///file:{path.as_posix()}?mode=ro&immutable=1&uri=true"


def on_vercel() -> bool:
    return bool(os.getenv("VERCEL"))


def database_url() -> str:
    url = os.getenv("DATABASE_URL")
    if url:
        return url
    if on_vercel() or (not LOCAL_DB.exists() and SNAPSHOT_DB.exists()):
        return sqlite_url(SNAPSHOT_DB, read_only=True)
    return DEFAULT_DATABASE_URL


def pipeline_database_url() -> str:
    """The pipeline always writes: DATABASE_URL or the local SQLite file, never the snapshot."""
    return os.getenv("DATABASE_URL") or DEFAULT_DATABASE_URL


LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
