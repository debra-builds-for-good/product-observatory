"""One throwaway database for the test session, migrated and filled with the synthetic data
(seeding takes a couple of seconds, and the analytics only read it).
Set TEST_DATABASE_URL to run the suite against Postgres instead."""
import os
import tempfile

import pytest

_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = os.getenv("TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ.pop("ANTHROPIC_API_KEY", None)   # never call the real API from tests


@pytest.fixture(scope="session", autouse=True)
def database():
    from observatory import db
    db.reset_engine()
    db.drop_all()
    db.init()
    yield
    db.drop_all()
    db.reset_engine()
