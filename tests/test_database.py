"""Database selection, failure recovery, and resuming a paused run."""

import threading
from typing import TypedDict

import pytest
from langgraph.graph import END, START, StateGraph

import config.database as database
import memory.checkpoints as checkpoints
from config.database import PostgresDatabase, SQLiteDatabase
from memory.company_memory import CompanyMemory
from memory.trip_store import TripStore
from tools.cache import TTLCache


def test_local_files_are_used_without_a_database_url():
    # conftest clears DATABASE_URL, so this also proves tests can't reach a
    # real database configured in .env.
    assert database.get_postgres() is None
    assert isinstance(database.open_database(":memory:"), SQLiteDatabase)


def test_failed_write_does_not_break_the_next_one(db):
    db.execute("CREATE TABLE t (id TEXT PRIMARY KEY)")
    db.execute("INSERT INTO t (id) VALUES (?)", ("a",))
    with pytest.raises(Exception):
        db.execute("INSERT INTO t (id) VALUES (?)", ("a",))
    assert db.execute("INSERT INTO t (id) VALUES (?)", ("b",)) == 1
    assert sorted(db.query("SELECT id FROM t")) == [("a",), ("b",)]


def test_simultaneous_first_starts(postgres_url):
    """Several instances booting against an empty database all succeed."""
    errors = []
    barrier = threading.Barrier(5)

    def boot():
        instance = PostgresDatabase(postgres_url)
        try:
            barrier.wait()
            TripStore(instance)
            TTLCache(instance)
            CompanyMemory(instance)
            checkpoints.make_checkpointer(instance)
        except Exception as exc:
            errors.append(exc)
        finally:
            instance.close()

    threads = [threading.Thread(target=boot) for _ in range(5)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert errors == []


def test_recovers_after_the_server_drops_connections(postgres):
    """Neon closes connections when it suspends an idle database."""
    with postgres.pool.connection() as conn:
        pid = conn.execute("SELECT pg_backend_pid()").fetchone()[0]
        # Killed from a second connection, as a suspend would.
        postgres.query("SELECT pg_terminate_backend(?)", (pid,))
    assert postgres.query("SELECT 1") == [(1,)]


class _State(TypedDict):
    plan: str
    decision: str


def _paused_graph(checkpointer):
    builder = StateGraph(_State)
    builder.add_node("plan", lambda s: {"plan": "₹ Goa 🏖️"})
    builder.add_node("human", lambda s: {"plan": f"{s['plan']} {s['decision']}"})
    builder.add_edge(START, "plan")
    builder.add_edge("plan", "human")
    builder.add_edge("human", END)
    return builder.compile(
        checkpointer=checkpointer, interrupt_before=["human"])


@pytest.mark.parametrize("backend", ["sqlite", "postgres"])
def test_paused_run_resumes_in_a_new_process(
    backend, request, monkeypatch, tmp_path
):
    if backend == "postgres":
        url = request.getfixturevalue("postgres_url")

        def new_process():
            instance = PostgresDatabase(url)
            request.addfinalizer(instance.close)
            return checkpoints.make_checkpointer(instance)
    else:
        monkeypatch.setattr(
            checkpoints, "CHECKPOINTS_DB", str(tmp_path / "c.sqlite"))
        new_process = checkpoints.make_checkpointer

    config = {"configurable": {"thread_id": "t"}}
    _paused_graph(new_process()).invoke({"plan": "", "decision": ""}, config)

    resumed = _paused_graph(new_process())
    assert resumed.get_state(config).next == ("human",)
    resumed.update_state(config, {"decision": "APPROVED"})
    assert resumed.invoke(None, config)["plan"] == "₹ Goa 🏖️ APPROVED"
