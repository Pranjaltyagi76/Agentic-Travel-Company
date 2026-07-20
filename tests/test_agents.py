"""Agent-level regressions."""

import agents.critic_agent as ca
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


def test_critic_agent_survives_unparseable_llm_review(monkeypatch):
    """An empty/malformed LLM review must not crash the critic node.

    parse_llm_json returns None when the model replies with truncated or
    non-JSON output — observed on 3/15 eval runs under rate limiting. The
    critic should fall back to its rule-based score instead of raising.
    """
    monkeypatch.setattr(ca, "llm_critic_review", lambda *a, **k: None)

    state = {
        "budget_report": {"total_estimated_cost": 40000},
        "flight_options": [{"airline": "IndiGo", "price": 8000}],
        "hotel_options": [{"name": "Beach Resort", "price": 3000}],
        "visa_report": {"visa_required": False},
        "weather_report": {"forecast": "Sunny"},
    }

    out = ca.critic_agent(state)

    # Rule-based results survive, and the node still reports completion.
    assert isinstance(out["critic_score"], int)
    assert out["critic_verdict"] in {"APPROVED", "WARNING", "REJECTED"}
    assert out["critic_feedback"]
    assert "Critic Agent" in out["completed_agents"]
