"""Measured evaluation harness for the AI Travel Company multi-agent workflow.

Runs the FULL graph (memory -> planner -> 7 research agents -> supervisor ->
critic -> human review) on every request in testset.json, auto-approves at the
human-in-the-loop interrupt so each run reaches a final plan, and records only
metrics that are directly observed from the run. Nothing here is estimated.

How each metric is obtained
---------------------------
- latency_s        : wall-clock time (time.perf_counter) around the two graph
                     calls that take a request to an APPROVED final plan.
- llm_calls /      : read from config.metrics.usage_tracker, a callback on the
  tokens             shared ChatGroq LLM. It counts every llm.invoke and sums
                     Groq-reported prompt/completion tokens. Reset before each
                     run, snapshotted after -> exact per-run totals.
- completion       : each of the 7 research agents is checked for non-empty
                     output in the final merged state (see AGENT_OUTPUT_KEYS).
                     NOTE: several agents fall back to placeholder data on tool
                     failure, so "returned output" is near-guaranteed; the
                     genuine-source signal is reported separately via tool_logs.
- budget_adherence : final Budget Agent estimate (budget_report
                     .estimated_trip_cost) <= the user's stated budget.
- structural       : the itinerary list has exactly one entry per requested day
                     (day numbers == 1..N).
- tool_fallbacks   : count of tool_logs entries with success == False (a real,
                     observed failure/fallback signal). LLM-level retries are
                     discussed in RESULTS.md (they are not separately counted).

Run:  .venv/Scripts/python.exe eval/run_eval.py
"""

import json
import os
import sys
import time
import traceback
import statistics
from datetime import datetime, timezone

# Make the project root importable when run as `python eval/run_eval.py`.
_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.dirname(_HERE)
sys.path.insert(0, _ROOT)

from dotenv import load_dotenv
load_dotenv(os.path.join(_ROOT, ".env"))

from graph.runner import start_planning, submit_human_decision, get_run_state
from config.metrics import usage_tracker

TESTSET_PATH = os.path.join(_HERE, "testset.json")
RAW_PATH = os.path.join(_HERE, "results_raw.jsonl")
SUMMARY_PATH = os.path.join(_HERE, "results_summary.json")
RESULTS_MD_PATH = os.path.join(_HERE, "RESULTS.md")

# The 7 research agents and the state key each one populates. A run "completes"
# an agent when its key holds non-empty output in the final merged state.
AGENT_OUTPUT_KEYS = {
    "Budget Agent": "budget_report",
    "Flight Agent": "flight_options",
    "Hotel Agent": "hotel_options",
    "Visa Agent": "visa_report",
    "Weather Agent": "weather_report",
    "Deals Agent": "deals_report",
    "Itinerary Agent": "itinerary",
}


def _non_empty(value):
    if value is None:
        return False
    if isinstance(value, dict):
        # A budget_report that is all-None/zero still counts as "returned"; we
        # only require the container to be non-empty here.
        return len(value) > 0
    if isinstance(value, (list, str)):
        return len(value) > 0
    return bool(value)


def _agent_completion(state):
    """Which of the 7 research agents returned non-empty output."""
    result = {}
    for agent, key in AGENT_OUTPUT_KEYS.items():
        result[agent] = _non_empty(state.get(key))
    return result


def _structural_validity(state, requested_days):
    """True if the itinerary has exactly one entry per requested day (1..N)."""
    itinerary = state.get("itinerary")
    if not isinstance(itinerary, list) or not itinerary:
        return False, 0, False
    itin_len = len(itinerary)
    try:
        day_numbers = sorted(int(d.get("day")) for d in itinerary if isinstance(d, dict))
    except (TypeError, ValueError):
        day_numbers = []
    days_covered = day_numbers == list(range(1, requested_days + 1))
    return days_covered, itin_len, days_covered


def _budget_adherence(state, stated_budget):
    """final estimated cost <= user's stated budget."""
    report = state.get("budget_report") or {}
    estimated = report.get("estimated_trip_cost")
    if estimated is None:
        return None, None
    try:
        return (int(estimated) <= int(stated_budget)), int(estimated)
    except (TypeError, ValueError):
        return None, estimated


def _tool_fallbacks(state):
    """Observed tool failures/fallbacks: tool_logs entries with success False."""
    logs = state.get("tool_logs") or []
    total = len(logs)
    failed = sum(1 for e in logs if isinstance(e, dict) and e.get("success") is False)
    sources = {}
    for e in logs:
        if isinstance(e, dict):
            src = e.get("source", "unknown")
            sources[src] = sources.get(src, 0) + 1
    return total, failed, sources


def run_one(req):
    """Execute the full workflow for one request and return a metrics record."""
    rid = req["id"]
    thread_id = f"eval-{rid}-{int(time.time())}"

    record = {
        "id": rid,
        "query": req["query"],
        "destination": req["destination"],
        "requested_days": req["days"],
        "stated_budget": req["budget"],
        "travelers": req["travelers"],
        "constraint": req["constraint"],
        "ok": False,
        "error": None,
    }

    usage_tracker.reset()
    t0 = time.perf_counter()
    try:
        # Phase 1: run to the human-review interrupt.
        start_planning(req["query"], thread_id)
        # Phase 2: auto-approve and resume to END -> final plan.
        submit_human_decision(thread_id, "APPROVED", "")
        t1 = time.perf_counter()

        state = get_run_state(thread_id)
        snap = usage_tracker.snapshot()

        completion = _agent_completion(state)
        all_seven = all(completion.values())
        days_covered, itin_len, _ = _structural_validity(state, req["days"])
        within_budget, estimated_cost = _budget_adherence(state, req["budget"])
        tool_total, tool_failed, tool_sources = _tool_fallbacks(state)

        record.update({
            "ok": True,
            "latency_s": round(t1 - t0, 2),
            "llm_calls": snap["llm_calls"],
            "input_tokens": snap["input_tokens"],
            "output_tokens": snap["output_tokens"],
            "total_tokens": snap["total_tokens"],
            "estimated_cost_usd": snap["estimated_cost_usd"],
            "agent_completion": completion,
            "all_seven_returned": all_seven,
            "extracted_days": (state.get("extracted_requirements") or {}).get("days"),
            "extracted_budget": (state.get("extracted_requirements") or {}).get("budget"),
            "itinerary_len": itin_len,
            "structural_valid": days_covered,
            "estimated_trip_cost": estimated_cost,
            "within_budget": within_budget,
            "budget_status": (state.get("budget_report") or {}).get("budget_status"),
            "tool_calls_total": tool_total,
            "tool_fallbacks": tool_failed,
            "tool_sources": tool_sources,
            "trip_approved": state.get("trip_approved"),
        })
    except Exception as exc:  # a hard failure is itself a measured outcome
        record["ok"] = False
        record["error"] = f"{type(exc).__name__}: {exc}"
        record["traceback"] = traceback.format_exc()
        record["latency_s"] = round(time.perf_counter() - t0, 2)

    return record


def _median(values):
    vals = [v for v in values if isinstance(v, (int, float))]
    return round(statistics.median(vals), 2) if vals else None


def _pct(count, total):
    return round(100.0 * count / total, 1) if total else 0.0


def summarize(records):
    ok = [r for r in records if r.get("ok")]
    n = len(records)
    n_ok = len(ok)

    summary = {
        "generated_utc": datetime.now(timezone.utc).isoformat(),
        "total_requests": n,
        "runs_completed_without_exception": n_ok,
        "runs_failed_with_exception": n - n_ok,
    }
    if ok:
        summary.update({
            "median_latency_s": _median([r["latency_s"] for r in ok]),
            "median_llm_calls": _median([r["llm_calls"] for r in ok]),
            "median_total_tokens": _median([r["total_tokens"] for r in ok]),
            "median_input_tokens": _median([r["input_tokens"] for r in ok]),
            "median_output_tokens": _median([r["output_tokens"] for r in ok]),
            "completion_rate_all7_pct": _pct(sum(1 for r in ok if r["all_seven_returned"]), n_ok),
            "budget_adherence_pct": _pct(sum(1 for r in ok if r["within_budget"]), n_ok),
            "structural_validity_pct": _pct(sum(1 for r in ok if r["structural_valid"]), n_ok),
            "median_tool_fallbacks": _median([r["tool_fallbacks"] for r in ok]),
            "total_tool_fallbacks": sum(r["tool_fallbacks"] for r in ok),
        })
    return summary


def _cell(v):
    return "—" if v is None else v


def write_results_md(records, summary):
    ok = [r for r in records if r.get("ok")]
    lines = []
    lines.append("# AI Travel Company — Measured Evaluation Results")
    lines.append("")
    lines.append(f"_Generated: {summary['generated_utc']}_")
    lines.append("")
    lines.append(
        f"Ran the full multi-agent workflow on **{summary['total_requests']} "
        f"varied trip requests** (see `testset.json`). "
        f"**{summary['runs_completed_without_exception']}** completed without an "
        f"exception; **{summary['runs_failed_with_exception']}** raised an exception."
    )
    lines.append("")
    lines.append("Every number below is observed at runtime, not estimated. "
                 "See `run_eval.py` for exactly how each is measured.")
    lines.append("")

    lines.append("## Medians (runs that completed)")
    lines.append("")
    lines.append("| Metric | Median |")
    lines.append("|---|---|")
    lines.append(f"| End-to-end latency (s) | {_cell(summary.get('median_latency_s'))} |")
    lines.append(f"| LLM calls per itinerary | {_cell(summary.get('median_llm_calls'))} |")
    lines.append(f"| Total tokens per itinerary | {_cell(summary.get('median_total_tokens'))} |")
    lines.append(f"| Input tokens per itinerary | {_cell(summary.get('median_input_tokens'))} |")
    lines.append(f"| Output tokens per itinerary | {_cell(summary.get('median_output_tokens'))} |")
    lines.append(f"| Tool fallbacks per run | {_cell(summary.get('median_tool_fallbacks'))} |")
    lines.append("")

    lines.append("## Rates (runs that completed)")
    lines.append("")
    lines.append("| Metric | Value | Definition |")
    lines.append("|---|---|---|")
    lines.append(f"| Completion rate | {_cell(summary.get('completion_rate_all7_pct'))}% | "
                 "all 7 research agents returned non-empty output |")
    lines.append(f"| Budget adherence | {_cell(summary.get('budget_adherence_pct'))}% | "
                 "final estimated cost <= user's stated budget |")
    lines.append(f"| Structural validity | {_cell(summary.get('structural_validity_pct'))}% | "
                 "itinerary has exactly one entry per requested day |")
    lines.append("")

    lines.append("## Full per-run table")
    lines.append("")
    header = ("| id | destination | days | budget (₹) | latency s | LLM calls | "
              "tokens | 7/7 | est. cost (₹) | within budget | itin days | struct ok | "
              "tool fallbacks | exception |")
    sep = "|" + "---|" * 15
    lines.append(header)
    lines.append(sep)
    for r in records:
        if r.get("ok"):
            lines.append(
                f"| {r['id']} | {r['destination']} | {r['requested_days']} | "
                f"{r['stated_budget']} | {r['latency_s']} | {r['llm_calls']} | "
                f"{r['total_tokens']} | {'yes' if r['all_seven_returned'] else 'NO'} | "
                f"{_cell(r['estimated_trip_cost'])} | "
                f"{'yes' if r['within_budget'] else 'no'} | "
                f"{r['itinerary_len']}/{r['requested_days']} | "
                f"{'yes' if r['structural_valid'] else 'no'} | "
                f"{r['tool_fallbacks']}/{r['tool_calls_total']} | — |"
            )
        else:
            lines.append(
                f"| {r['id']} | {r['destination']} | {r['requested_days']} | "
                f"{r['stated_budget']} | {_cell(r.get('latency_s'))} | — | — | — | — | "
                f"— | — | — | — | {r.get('error')} |"
            )
    lines.append("")

    lines.append("## Per-agent completion detail")
    lines.append("")
    if ok:
        agents = list(AGENT_OUTPUT_KEYS.keys())
        lines.append("| Agent | Runs returning output | Rate |")
        lines.append("|---|---|---|")
        for a in agents:
            c = sum(1 for r in ok if r["agent_completion"].get(a))
            lines.append(f"| {a} | {c}/{len(ok)} | {_pct(c, len(ok))}% |")
        lines.append("")

    lines.append("## Honesty notes / what is NOT claimed")
    lines.append("")
    lines.append("- **Completion rate measures *that* each agent returned non-empty "
                 "output, not that the output is correct.** Several agents fall back to "
                 "placeholder data on tool failure, so this rate is optimistic by design. "
                 "The `tool fallbacks` column shows how many tool calls per run used a "
                 "fallback source instead of a genuine result — that is the honest "
                 "data-quality signal.")
    lines.append("- **Budget adherence uses the system's own LLM-generated cost "
                 "estimate**, not real booked prices. It answers \"does the plan's stated "
                 "estimate fit the budget,\" not \"is the estimate accurate.\"")
    lines.append("- **LLM-level retries are not separately counted.** JSON re-prompts "
                 "(`invoke_llm_json`) and Groq SDK rate-limit retries do occur; a JSON "
                 "re-prompt shows up as an extra LLM call in the token counts, but the "
                 "harness cannot attribute which calls were retries. The only directly "
                 "observed failure signal is the tool-fallback count.")
    lines.append("- **Token counts come from Groq's API-reported usage** via the "
                 "`UsageTracker` callback; they are exact, not tokenizer estimates.")
    lines.append("- Latency is wall-clock and includes any network/rate-limit waits, so "
                 "it reflects real free-tier conditions on the run date.")
    lines.append("")
    with open(RESULTS_MD_PATH, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def main():
    with open(TESTSET_PATH, encoding="utf-8") as f:
        testset = json.load(f)
    requests = testset["requests"]

    # Fresh raw log each run.
    open(RAW_PATH, "w", encoding="utf-8").close()

    records = []
    for i, req in enumerate(requests, 1):
        print(f"[{i}/{len(requests)}] id={req['id']} {req['destination']} "
              f"{req['days']}d ...", flush=True)
        rec = run_one(req)
        records.append(rec)
        with open(RAW_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec) + "\n")
        status = "OK" if rec["ok"] else f"FAIL ({rec['error']})"
        extra = ""
        if rec["ok"]:
            extra = (f" latency={rec['latency_s']}s calls={rec['llm_calls']} "
                     f"tokens={rec['total_tokens']} 7/7={rec['all_seven_returned']} "
                     f"budget_ok={rec['within_budget']} struct={rec['structural_valid']}")
        print(f"      -> {status}{extra}", flush=True)

    summary = summarize(records)
    with open(SUMMARY_PATH, "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    write_results_md(records, summary)

    print("\n=== SUMMARY ===", flush=True)
    print(json.dumps(summary, indent=2), flush=True)


if __name__ == "__main__":
    main()
