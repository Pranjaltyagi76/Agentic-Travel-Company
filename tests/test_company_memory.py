"""Company memory: the JSON-file trip log the memory agent reads."""

import json
import threading

import memory.company_memory as cm


def _use_tmp_file(monkeypatch, tmp_path):
    path = tmp_path / "company_memory.json"
    monkeypatch.setattr(cm, "MEMORY_FILE", str(path))
    return path


def test_roundtrip(monkeypatch, tmp_path):
    _use_tmp_file(monkeypatch, tmp_path)

    assert cm.load_memory() == []          # missing file -> empty, no raise

    cm.add_trip_memory("Goa", 40000, True, "great")
    cm.add_trip_memory("Bali", 90000, False, "too pricey")

    assert [t["destination"] for t in cm.load_memory()] == ["Goa", "Bali"]
    assert cm.get_destination_history("Goa")[0]["budget"] == 40000
    assert cm.get_destination_history("Tokyo") == []


def test_corrupt_file_degrades_to_empty(monkeypatch, tmp_path):
    """A truncated file should cost us recall, not crash the run."""
    path = _use_tmp_file(monkeypatch, tmp_path)
    path.write_text('[{"destination": "Goa"', encoding="utf-8")

    assert cm.load_memory() == []
    assert cm.get_destination_history("Goa") == []

    # ...and the next write repairs it.
    cm.add_trip_memory("Goa", 1, True, "")
    assert len(cm.load_memory()) == 1


def test_non_list_content_is_ignored(monkeypatch, tmp_path):
    path = _use_tmp_file(monkeypatch, tmp_path)
    path.write_text('{"not": "a list"}', encoding="utf-8")
    assert cm.load_memory() == []


def test_entries_without_destination_do_not_raise(monkeypatch, tmp_path):
    """The file is hand-editable, so tolerate missing keys."""
    path = _use_tmp_file(monkeypatch, tmp_path)
    path.write_text(
        json.dumps([{"budget": 1}, "junk", {"destination": "Goa"}]),
        encoding="utf-8",
    )
    assert cm.get_destination_history("Goa") == [{"destination": "Goa"}]


def test_history_is_capped(monkeypatch, tmp_path):
    _use_tmp_file(monkeypatch, tmp_path)
    monkeypatch.setattr(cm, "MAX_ENTRIES", 5)

    for i in range(12):
        cm.add_trip_memory(f"City{i}", i, True, "")

    kept = cm.load_memory()
    assert len(kept) == 5
    # newest survive, oldest are dropped
    assert [t["destination"] for t in kept] == [f"City{i}" for i in range(7, 12)]


def test_concurrent_appends_do_not_lose_writes(monkeypatch, tmp_path):
    """The research agents append from parallel threads."""
    _use_tmp_file(monkeypatch, tmp_path)

    def worker(n):
        cm.add_trip_memory(f"City{n}", n, True, "")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    saved = cm.load_memory()
    assert len(saved) == 20
    assert {t["destination"] for t in saved} == {f"City{i}" for i in range(20)}


def test_write_leaves_no_temp_files(monkeypatch, tmp_path):
    """Atomic write swaps a temp file in; it must not linger."""
    path = _use_tmp_file(monkeypatch, tmp_path)
    cm.add_trip_memory("Goa", 1, True, "")

    assert path.exists()
    assert [p.name for p in tmp_path.iterdir()] == ["company_memory.json"]
