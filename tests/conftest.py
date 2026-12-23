import os

import pandas as pd
import pytest

from churn.cleaning import clean
from churn.config import RAW_CSV
from churn.database import get_engine, load
from web import create_app


@pytest.fixture(scope="session")
def raw():
    return pd.read_csv(RAW_CSV)


@pytest.fixture(scope="session")
def df(raw):
    return clean(raw)


@pytest.fixture(scope="session")
def db_url(tmp_path_factory):
    """SQLite by default. Set TEST_DATABASE_URL to test against an empty MySQL database."""
    path = tmp_path_factory.mktemp("db") / "test.db"
    return os.getenv("TEST_DATABASE_URL") or f"sqlite:///{path.as_posix()}"


@pytest.fixture(scope="session")
def engine(df, db_url):
    engine = get_engine(db_url)
    load(df, engine)
    return engine


@pytest.fixture(scope="session")
def client(engine, db_url):
    return create_app(db_url).test_client()
