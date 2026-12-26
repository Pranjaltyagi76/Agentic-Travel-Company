"""Durable storage for graph runs.

A run pauses for human review and may be resumed much later, by a different
process. Its state is keyed by thread_id and lives in Postgres when
DATABASE_URL is set, otherwise in a local SQLite file.
"""

import sqlite3

from config.database import get_postgres
from config.paths import CHECKPOINTS_DB


def make_checkpointer(postgres=None):

    postgres = postgres or get_postgres()

    if postgres:
        from langgraph.checkpoint.postgres import PostgresSaver

        class SetupSaver(PostgresSaver):
            # Our setup runs in a transaction, where indexes can't be built
            # CONCURRENTLY. That only matters for tables already in use.
            MIGRATIONS = [
                sql.replace("CONCURRENTLY ", "")
                for sql in PostgresSaver.MIGRATIONS
            ]

        postgres.setup(lambda conn: SetupSaver(conn).setup())
        return PostgresSaver(postgres.pool)

    from langgraph.checkpoint.sqlite import SqliteSaver

    # check_same_thread=False + WAL let the parallel research agents, which
    # run in worker threads, share the connection safely.
    conn = sqlite3.connect(CHECKPOINTS_DB, check_same_thread=False)
    conn.execute("PRAGMA journal_mode=WAL")

    checkpointer = SqliteSaver(conn)
    checkpointer.setup()
    return checkpointer
