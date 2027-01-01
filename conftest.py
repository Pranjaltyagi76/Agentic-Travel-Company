"""Pytest bootstrap: make the test run hermetic.

- Ensure the project root is importable.
- Provide dummy API keys BEFORE any agent/config import so constructing the
  LLM/tool clients never requires real credentials or network access.
- Keep tests away from real data: ignore DATABASE_URL (even one set in .env)
  and put local files in a temporary folder.

Storage tests use the `db` fixture and run on SQLite. Set TEST_DATABASE_URL to
run them on Postgres as well, as CI does.
"""

import os
import sys
import tempfile
import uuid

import pytest

sys.path.insert(0, os.path.dirname(__file__))

os.environ.setdefault("GROQ_API_KEY", "test-dummy-groq-key")
os.environ.setdefault("TAVILY_API_KEY", "test-dummy-tavily-key")
os.environ.setdefault("OPENWEATHER_API_KEY", "test-dummy-weather-key")
os.environ["DATABASE_URL"] = ""
for name in ("CLOUDFLARE_ACCOUNT_ID", "CLOUDFLARE_API_TOKEN", "ADMIN_EMAILS"):
    os.environ[name] = ""
os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="travel-tests-")


@pytest.fixture
def postgres_url():
    """A Postgres URL whose tables live in a schema private to this test."""
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.skip("TEST_DATABASE_URL is not set")

    import psycopg

    schema = f"test_{uuid.uuid4().hex}"
    with psycopg.connect(url, autocommit=True) as conn:
        conn.execute(f"CREATE SCHEMA {schema}")
        separator = "&" if "?" in url else "?"
        yield f"{url}{separator}options=-csearch_path%3D{schema}"
        conn.execute(f"DROP SCHEMA {schema} CASCADE")


@pytest.fixture
def postgres(postgres_url):
    from config.database import PostgresDatabase

    database = PostgresDatabase(postgres_url)
    yield database
    database.close()


@pytest.fixture(params=["sqlite", "postgres"])
def db(request):
    if request.param == "postgres":
        return request.getfixturevalue("postgres")

    from config.database import SQLiteDatabase

    return SQLiteDatabase(":memory:")
