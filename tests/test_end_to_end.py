"""Runs the real pipeline command on a new database, then opens every page."""
import os
import subprocess
import sys

from churn.config import ROOT
from web import create_app


def test_raw_file_to_web_page(tmp_path):
    url = f"sqlite:///{(tmp_path / 'e2e.db').as_posix()}"
    run = subprocess.run([sys.executable, "run_pipeline.py"], cwd=ROOT, text=True,
                         capture_output=True, env={**os.environ, "DATABASE_URL": url})
    assert run.returncode == 0, run.stdout + run.stderr
    assert "churn rate 26.5% (1,869 of 7,043 customers)" in run.stdout

    client = create_app(url).test_client()
    for path in ("/", "/summary", "/segments", "/customers", "/customers.csv", "/report.csv", "/method", "/health"):
        assert client.get(path).status_code == 200


def test_pipeline_reports_a_bad_connection():
    bad = "mysql+pymysql://nobody:wrong@127.0.0.1:1/none"
    run = subprocess.run([sys.executable, "run_pipeline.py"], cwd=ROOT, text=True,
                         capture_output=True, env={**os.environ, "DATABASE_URL": bad})
    assert run.returncode == 1
    assert "Check that the server is running" in run.stdout
