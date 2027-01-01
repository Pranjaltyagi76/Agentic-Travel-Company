"""Where persistent data lives: Postgres when configured, else local files.

Set DATABASE_URL (Neon in production) and everything that must outlive a
process goes there: paused runs, the tool cache, saved trips and trip memory.
Serverless hosts have no lasting disk, so a deployment needs it. Without it
the app uses SQLite files under DATA_DIR, which is enough for local work.

The stores write one SQL dialect that both databases accept, with `?` for
parameters. Avoid literal `?` and `%` in their queries.
"""

import atexit
import os
import sqlite3
import threading

from dotenv import load_dotenv

load_dotenv()

DATABASE_URL = (os.getenv("DATABASE_URL") or "").strip()

# Arbitrary number identifying this app's "creating tables" lock.
_SETUP_LOCK = 7_203_115


class SQLiteDatabase:

    def __init__(self, path):
        self._lock = threading.Lock()
        self._conn = sqlite3.connect(path, check_same_thread=False)

    def query(self, sql, params=()):
        """Run a SELECT; returns a list of tuples."""
        with self._lock:
            return self._conn.execute(sql, params).fetchall()

    def execute(self, sql, params=()):
        """Run and commit a write; returns the number of affected rows."""
        with self._lock:
            try:
                count = self._conn.execute(sql, params).rowcount
                self._conn.commit()
            except BaseException:
                # Don't leave a failed write's transaction open for the next.
                self._conn.rollback()
                raise
            return count

    def size(self):
        """Bytes used."""
        return self.query("SELECT page_count * page_size FROM "
                          "pragma_page_count(), pragma_page_size()")[0][0]

    def setup(self, create):
        """Run `create(connection)`, which creates any missing tables."""
        with self._lock:
            create(self._conn)
            self._conn.commit()


class PostgresDatabase:

    def __init__(self, url):
        # Imported here so local SQLite use doesn't need the driver.
        from psycopg_pool import ConnectionPool

        self.pool = ConnectionPool(
            url,
            # Connect on first use, and hold nothing open while idle, so Neon
            # can suspend and serverless instances don't hoard connections.
            min_size=0,
            max_size=5,
            max_idle=60,
            timeout=15,
            # Neon drops connections when it suspends; replace dead ones
            # instead of handing them out.
            check=ConnectionPool.check_connection,
            kwargs={
                "autocommit": True,
                # Neon's pooled endpoint can switch server connections between
                # statements, which breaks prepared statements.
                "prepare_threshold": None,
                "connect_timeout": 15,
            },
            open=True,
        )

    def query(self, sql, params=()):
        with self.pool.connection() as conn:
            return conn.execute(sql.replace("?", "%s"), params).fetchall()

    def execute(self, sql, params=()):
        with self.pool.connection() as conn:
            return conn.execute(sql.replace("?", "%s"), params).rowcount

    def size(self):
        """Bytes used."""
        return self.query("SELECT pg_database_size(current_database())")[0][0]

    def setup(self, create):
        """Run `create(connection)`, which creates any missing tables.

        Serverless instances can start at the same moment, and even CREATE
        TABLE IF NOT EXISTS fails when two of them race, so one goes at a
        time. The lock lasts until the transaction ends because Neon's pooled
        endpoint doesn't support session locks. `create` must do all its work
        on the connection it is given.
        """
        with self.pool.connection() as conn, conn.transaction():
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (_SETUP_LOCK,))
            create(conn)

    def close(self):
        self.pool.close()


def add_column(conn, table, column, definition):
    """Inside setup(): add a column to an existing table if it's missing."""
    if isinstance(conn, sqlite3.Connection):
        names = [row[1] for row in conn.execute(f"PRAGMA table_info({table})")]
        if column not in names:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
    else:
        conn.execute(
            f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS {column} {definition}")


_postgres = None
_postgres_lock = threading.Lock()


def get_postgres():
    """The process-wide Postgres database, or None if not configured."""
    global _postgres
    if not DATABASE_URL:
        return None
    with _postgres_lock:
        if _postgres is None:
            _postgres = PostgresDatabase(DATABASE_URL)
            atexit.register(_postgres.close)
        return _postgres


def open_database(sqlite_path):
    """The database a store should use; `sqlite_path` is the local fallback."""
    return get_postgres() or SQLiteDatabase(sqlite_path)
