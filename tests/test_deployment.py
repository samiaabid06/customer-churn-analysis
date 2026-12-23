"""The read-only snapshot used on Vercel, and the deployment configuration."""
import json
import os
import subprocess
import sys

import pytest

from churn import queries as q
from churn.config import ROOT, SNAPSHOT_DB, sqlite_url
from churn.database import get_engine


@pytest.fixture(scope="module")
def snapshot():
    assert SNAPSHOT_DB.exists(), "Run python run_pipeline.py --snapshot"
    return get_engine(sqlite_url(SNAPSHOT_DB, read_only=True))


def test_snapshot_matches_the_raw_data(snapshot, df):
    s = q.summary(snapshot)
    assert (s["customers"], s["churned"]) == (len(df), int(df["ChurnFlag"].sum())) == (7043, 1869)
    assert s["lost_revenue"] == pytest.approx(df.loc[df["ChurnFlag"] == 1, "MonthlyCharges"].sum())
    assert round(s["lost_revenue"]) == 139131


def test_snapshot_is_small_enough_to_ship():
    assert SNAPSHOT_DB.stat().st_size < 10 * 1024 * 1024


def test_snapshot_is_opened_read_only(snapshot):
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    with pytest.raises(OperationalError):
        with snapshot.begin() as conn:
            conn.execute(text("DELETE FROM customers"))


def test_vercel_mode_uses_the_snapshot(tmp_path):
    """Import the real entrypoint with VERCEL=1, as the Vercel runtime does."""
    code = ("import app; c = app.app.test_client(); "
            "import sys; r = c.get('/health').get_json(); "
            "assert r['customers'] == 7043, r; assert 'read-only' in r['source'], r; "
            "assert all(c.get(p).status_code == 200 for p in "
            "['/', '/summary', '/segments', '/customers', '/customers.csv', '/report.csv', '/method']); "
            "print('ok')")
    env = {k: v for k, v in os.environ.items() if k != "DATABASE_URL"} | {"VERCEL": "1"}
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr
    assert run.stdout.strip().endswith("ok")


def test_web_app_does_not_need_pandas():
    """Pandas is not in the Vercel requirements, so the web code must not import it."""
    code = ("import sys; sys.modules['pandas'] = None; sys.modules['numpy'] = None; "
            "import app; print('ok')")
    env = {**os.environ, "VERCEL": "1"}
    run = subprocess.run([sys.executable, "-c", code], cwd=ROOT, env=env, capture_output=True, text=True)
    assert run.returncode == 0, run.stderr


def test_runtime_requirements_are_lean():
    names = {line.split(">")[0].split("=")[0].strip().lower()
             for line in (ROOT / "requirements.txt").read_text().splitlines()
             if line.strip() and not line.startswith("#")}
    assert names == {"flask", "sqlalchemy", "python-dotenv"}


def test_vercel_config():
    config = json.loads((ROOT / "vercel.json").read_text())
    excluded = config["functions"]["app.py"]["excludeFiles"]
    assert "data/raw/**" in excluded and "data/snapshot" not in excluded
    assert (ROOT / "public" / "static" / "style.css").exists()


def test_gitignore_protects_secrets_but_keeps_the_snapshot():
    ignored = (ROOT / ".gitignore").read_text().splitlines()
    assert ".env" in ignored and ".venv/" in ignored
    assert not any(line.startswith("data/snapshot/churn.db") for line in ignored)
