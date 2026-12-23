"""Table definitions, loading and engine management. Works on MySQL and SQLite.

This module deliberately avoids importing Pandas: the web app (and the Vercel
function) only needs SQLAlchemy to read the data.
"""
from __future__ import annotations

import hashlib
import logging
import sqlite3
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING

from sqlalchemy import (
    Column, Engine, Integer, MetaData, Numeric, String, Table, create_engine, delete, inspect, select,
)

from churn.config import database_url
from churn.schema import EXPECTED_COLUMNS

if TYPE_CHECKING:  # pragma: no cover
    import pandas as pd

log = logging.getLogger(__name__)
metadata = MetaData()

_NUMBERS = {"tenure": Integer, "MonthlyCharges": Numeric(8, 2, asdecimal=False),
            "TotalCharges": Numeric(10, 2, asdecimal=False)}
_INDEXED = {"Contract", "tenure", "Churn", "InternetService", "MonthlyCharges"}

customers = Table(
    "customers", metadata,
    Column("customerID", String(20), primary_key=True),
    *[Column(name, _NUMBERS.get(name, String(40)), nullable=False, index=name in _INDEXED)
      for name in EXPECTED_COLUMNS if name != "customerID"],
    Column("ChurnFlag", Integer, nullable=False, index=True),
    Column("TenureGroup", String(20), nullable=False),
    Column("ChargeGroup", String(20), nullable=False),
)

# One row per fact about the last pipeline run, shown as "data status" in the app.
dataset_info = Table(
    "dataset_info", metadata,
    Column("key", String(40), primary_key=True),
    Column("value", String(200), nullable=False),
)


@lru_cache(maxsize=8)
def _cached_engine(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True)


def get_engine(url: str | None = None) -> Engine:
    """One engine (and connection pool) per database URL for the life of the process."""
    return _cached_engine(url or database_url())


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def load(df: "pd.DataFrame", engine: Engine, source: Path | None = None) -> int:
    """Replace the table contents in one transaction and return the row count."""
    metadata.create_all(engine)
    rows = df.to_dict("records")
    info = {
        "loaded_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "row_count": str(len(rows)),
        "churned_count": str(int(df["ChurnFlag"].sum())),
    }
    if source is not None and source.exists():
        info |= {"source_file": source.name, "source_sha256": file_sha256(source)[:16]}
    with engine.begin() as conn:
        conn.execute(delete(customers))
        conn.execute(customers.insert(), rows)
        conn.execute(delete(dataset_info))
        conn.execute(dataset_info.insert(), [{"key": k, "value": v} for k, v in info.items()])
    log.info("Loaded %s rows into %s", len(rows), engine.dialect.name)
    return len(rows)


def dataset_status(engine: Engine) -> dict:
    """Facts about the loaded data. Empty if the database predates the info table."""
    try:
        if not inspect(engine).has_table("dataset_info"):
            return {}
        with engine.connect() as conn:
            return {r.key: r.value for r in conn.execute(select(dataset_info))}
    except Exception:  # status is informative only; never break a page over it
        log.warning("Could not read dataset status", exc_info=True)
        return {}


def build_snapshot(df: "pd.DataFrame", path: Path, source: Path | None = None) -> int:
    """Write a compact, self-contained SQLite file for read-only deployments."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    engine = create_engine(f"sqlite:///{tmp.as_posix()}")
    try:
        count = load(df, engine, source)
    finally:
        engine.dispose()
    # VACUUM makes the file compact; journal_mode=DELETE leaves no -wal sidecar files.
    conn = sqlite3.connect(tmp)
    try:
        conn.execute("PRAGMA journal_mode=DELETE")
        conn.execute("VACUUM")
    finally:
        conn.close()
    tmp.replace(path)
    return count
