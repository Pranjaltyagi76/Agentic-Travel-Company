"""State reducers that make the parallel fan-out safe."""

from state.company_state import merge_unique, merge_tasks, take_last


def test_merge_unique_dedups_and_preserves_order():
    assert merge_unique(["a"], ["a", "b"]) == ["a", "b"]
    assert merge_unique([], []) == []
    assert merge_unique(None, ["x"]) == ["x"]


def test_merge_unique_parallel_log_accumulation():
    prior = [{"agent": "Planner"}]
    a = prior + [{"agent": "Flight"}]
    b = prior + [{"agent": "Hotel"}]
    merged = merge_unique(merge_unique(prior, a), b)
    assert [e["agent"] for e in merged] == ["Planner", "Flight", "Hotel"]


def test_merge_tasks_completed_never_downgrades():
    base = [
        {"task_id": 1, "status": "Assigned"},
        {"task_id": 2, "status": "Assigned"},
    ]

    def mark(tid):
        return [
            {**t, "status": "Completed"} if t["task_id"] == tid else dict(t)
            for t in base
        ]

    state = base
    for ret in [mark(1), mark(2)]:
        state = merge_tasks(state, ret)

    assert {t["task_id"]: t["status"] for t in state} == {
        1: "Completed",
        2: "Completed",
    }


def test_merge_tasks_adds_new_ids():
    merged = merge_tasks(
        [{"task_id": 1, "status": "Assigned"}],
        [{"task_id": 2, "status": "Assigned"}],
    )
    assert {t["task_id"] for t in merged} == {1, 2}


def test_take_last_ignores_none():
    assert take_last("A", "B") == "B"
    assert take_last("A", None) == "A"
