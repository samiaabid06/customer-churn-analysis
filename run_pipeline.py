"""Raw CSV -> clean CSV -> database. Run with: python run_pipeline.py

Options:
  --snapshot   also rebuild data/snapshot/churn.db, the read-only database used on Vercel
"""
import argparse
import sys

import pandas as pd
from sqlalchemy.exc import SQLAlchemyError

from churn.cleaning import clean
from churn.config import CLEAN_CSV, RAW_CSV, SNAPSHOT_DB, pipeline_database_url, sqlite_url
from churn.database import build_snapshot, get_engine, load
from churn.queries import summary


def _verify(engine, df) -> tuple[bool, dict]:
    result = summary(engine)
    ok = result["customers"] == len(df) and result["churned"] == int(df["ChurnFlag"].sum())
    return ok, result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--snapshot", action="store_true", help="also rebuild the read-only deployment snapshot")
    args = parser.parse_args(argv)

    if not RAW_CSV.exists():
        print(f"Raw file not found: {RAW_CSV}")
        return 1
    raw = pd.read_csv(RAW_CSV)
    print(f"1. Read      {len(raw):,} rows, {raw.shape[1]} columns")

    df = clean(raw)
    CLEAN_CSV.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(CLEAN_CSV, index=False)
    print(f"2. Cleaned   {len(df):,} rows, {df.shape[1]} columns -> {CLEAN_CSV.name}")

    engine = get_engine(pipeline_database_url())
    try:
        count = load(df, engine, RAW_CSV)
        ok, result = _verify(engine, df)
    except SQLAlchemyError as error:
        print(f"\nCould not load the {engine.dialect.name} database: {error.__cause__ or error}")
        print("Check that the server is running, the database exists and DATABASE_URL is correct.")
        return 1
    print(f"3. Loaded    {count:,} rows into {engine.dialect.name}")
    print(f"4. Verified  churn rate {result['churn_rate']:.1f}% "
          f"({result['churned']:,} of {result['customers']:,} customers)")
    if not ok:
        print("The database does not match the cleaned file.")
        return 1

    if args.snapshot:
        build_snapshot(df, SNAPSHOT_DB, RAW_CSV)
        snap = get_engine(sqlite_url(SNAPSHOT_DB, read_only=True))
        ok, _ = _verify(snap, df)
        snap.dispose()
        size_kb = SNAPSHOT_DB.stat().st_size / 1024
        print(f"5. Snapshot  {SNAPSHOT_DB.relative_to(SNAPSHOT_DB.parents[2]).as_posix()} ({size_kb:,.0f} KB)")
        if not ok:
            print("The snapshot does not match the cleaned file.")
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
