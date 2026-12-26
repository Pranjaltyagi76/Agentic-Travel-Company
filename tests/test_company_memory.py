"""Company memory: the trip log the memory agent reads."""

import threading

import memory.company_memory as cm
from memory.company_memory import CompanyMemory


class _DownDatabase:
    """Its table exists, but every read and write fails."""

    def setup(self, create):
        pass

    def execute(self, sql, params=()):
        raise RuntimeError("database unreachable")

    def query(self, sql, params=()):
        raise RuntimeError("database unreachable")


def test_roundtrip_oldest_first(db):
    memory = CompanyMemory(db)
    assert memory.load() == []

    memory.add("Goa", 40000, True, "great")
    memory.add("Bali", None, False, "100% too pricey?")

    assert [t["destination"] for t in memory.load()] == ["Goa", "Bali"]
    assert memory.load("Goa") == [{
        "destination": "Goa", "budget": 40000,
        "approved": True, "comments": "great"}]
    assert memory.load("Bali")[0]["comments"] == "100% too pricey?"
    assert memory.load("Tokyo") == []


def test_survives_reopening(db):
    CompanyMemory(db).add("Goa", 1, True, "")
    assert len(CompanyMemory(db).load()) == 1


def test_only_the_newest_entries_are_loaded(db, monkeypatch):
    monkeypatch.setattr(cm, "MAX_ENTRIES", 5)
    memory = CompanyMemory(db)
    for i in range(12):
        memory.add(f"City{i}", i, True, "")
    assert [t["destination"] for t in memory.load()] == [
        f"City{i}" for i in range(7, 12)]


def test_concurrent_adds_do_not_lose_writes(db):
    memory = CompanyMemory(db)
    threads = [
        threading.Thread(target=memory.add, args=(f"City{i}", i, True, ""))
        for i in range(20)
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert {t["destination"] for t in memory.load()} == {
        f"City{i}" for i in range(20)}


def test_storage_failure_costs_recall_not_the_run():
    memory = CompanyMemory(_DownDatabase())
    memory.add("Goa", 1, True, "")
    assert memory.load() == []
