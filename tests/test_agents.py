"""Agent-level regressions."""

import agents.deals_agent as da
from tools.tool_response import ToolResponse


def test_deals_agent_marks_its_task_completed(monkeypatch):
    # Stub the deals tool so no network/LLM is needed.
    monkeypatch.setattr(
        da.tool_manager,
        "execute",
        lambda name, **k: ToolResponse(
            success=True, tool_name="Deals Tool", source="stub",
            data={"offers": [{"platform": "MMT", "title": "10% off"}]},
        ),
    )

    state = {
        "extracted_requirements": {"destination": "Goa"},
        "company_tasks": [
            {"task_id": 5, "task": "Find deals",
             "assigned_to": "Deals Agent", "status": "Assigned"},
            {"task_id": 4, "task": "Weather",
             "assigned_to": "Weather Agent", "status": "Assigned"},
        ],
    }

    out = da.deals_agent(state)
    tasks = {t["assigned_to"]: t["status"] for t in out["company_tasks"]}

    assert tasks["Deals Agent"] == "Completed"
    # unrelated tasks are left untouched
    assert tasks["Weather Agent"] == "Assigned"
    assert "Deals Agent" in out["completed_agents"]
