# AI Travel Company — Measured Evaluation Results

_Generated: 2026-07-13T19:15:49.580733+00:00_

Ran the full multi-agent workflow on **15 varied trip requests** (see `testset.json`). **12** completed without an exception; **3** raised an exception.

Every number below is observed at runtime, not estimated. See `run_eval.py` for exactly how each is measured.

## Medians (runs that completed)

| Metric | Median |
|---|---|
| End-to-end latency (s) | 70.56 |
| LLM calls per itinerary | 9.5 |
| Total tokens per itinerary | 15688.5 |
| Input tokens per itinerary | 12554.0 |
| Output tokens per itinerary | 2886.5 |
| Tool fallbacks per run | 0.0 |

## Rates (runs that completed)

| Metric | Value | Definition |
|---|---|---|
| Completion rate | 100.0% | all 7 research agents returned non-empty output |
| Budget adherence | 83.3% | final estimated cost <= user's stated budget |
| Structural validity | 100.0% | itinerary has exactly one entry per requested day |

## Full per-run table

| id | destination | days | budget (₹) | latency s | LLM calls | tokens | 7/7 | est. cost (₹) | within budget | itin days | struct ok | tool fallbacks | exception |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Paris | 6 | 300000 | 63.24 | 9 | 15974 | yes | 240000 | yes | 6/6 | yes | 0/6 | — |
| 2 | Goa | 5 | 40000 | 63.07 | 9 | 16594 | yes | 38000 | yes | 5/5 | yes | 0/6 | — |
| 3 | Tokyo | 10 | 800000 | 71.8 | 9 | 16594 | yes | 550000 | yes | 10/10 | yes | 0/6 | — |
| 4 | Dubai | 4 | 250000 | 48.88 | 10 | 15515 | yes | 180000 | yes | 4/4 | yes | 0/6 | — |
| 5 | Bali | 7 | 400000 | 69.32 | 11 | 18850 | yes | 650000 | no | 7/7 | yes | 0/6 | — |
| 6 | Jaipur | 3 | 25000 | 51.05 | 10 | 13235 | yes | 28000 | no | 3/3 | yes | 0/6 | — |
| 7 | Rome | 14 | 1000000 | 61.81 | 9 | 16544 | yes | 800000 | yes | 14/14 | yes | 0/6 | — |
| 8 | Bangkok | 5 | 150000 | 150.37 | — | — | — | — | — | — | — | — | AttributeError: 'NoneType' object has no attribute 'get' |
| 9 | Kerala | 8 | 200000 | 97.9 | 10 | 9981 | yes | 150000 | yes | 8/8 | yes | 3/6 | — |
| 10 | Singapore | 4 | 300000 | 153.09 | 11 | 14850 | yes | 120000 | yes | 4/4 | yes | 2/6 | — |
| 11 | Manali | 6 | 80000 | 172.14 | — | — | — | — | — | — | — | — | AttributeError: 'NoneType' object has no attribute 'get' |
| 12 | Istanbul | 9 | 500000 | 160.77 | 9 | 15862 | yes | 54000 | yes | 9/9 | yes | 2/6 | — |
| 13 | Barcelona | 3 | 200000 | 134.81 | — | — | — | — | — | — | — | — | AttributeError: 'NoneType' object has no attribute 'get' |
| 14 | Sydney | 12 | 1200000 | 136.55 | 10 | 14003 | yes | 900000 | yes | 12/12 | yes | 3/6 | — |
| 15 | New York | 7 | 600000 | 154.94 | 9 | 15510 | yes | 42000 | yes | 7/7 | yes | 1/6 | — |

## Per-agent completion detail

| Agent | Runs returning output | Rate |
|---|---|---|
| Budget Agent | 12/12 | 100.0% |
| Flight Agent | 12/12 | 100.0% |
| Hotel Agent | 12/12 | 100.0% |
| Visa Agent | 12/12 | 100.0% |
| Weather Agent | 12/12 | 100.0% |
| Deals Agent | 12/12 | 100.0% |
| Itinerary Agent | 12/12 | 100.0% |

## Failures observed (3 / 15 = 20%)

All three exceptions are the **same root cause**, not three different bugs:

- **Where:** `agents/citric_agent.py:455`, `critic_score = llm_review.get(...)`.
  (That file has since been renamed to `agents/critic_agent.py`.)
- **Why:** the critic's LLM review returns JSON that `parse_llm_json` can't parse
  (empty / malformed output), so `llm_review` is `None`. The critic then calls
  `.get()` on `None` and the graph node crashes. The supervisor guards this exact
  case (`if llm_review is None: llm_review = {}`); the critic does not.
- **When:** runs 8, 11, 13 — all in the second half of the batch, where Groq
  free-tier rate-limiting had pushed latencies to 130–172 s and made truncated /
  empty model replies more likely. This is consistent with (not proof of)
  rate-limiting being the trigger.
- **Fix:** add the same `None` guard the supervisor uses. It was left unpatched
  when this report was written — the task was to measure, not to change source.

> **Update (post-run):** the guard has since been applied in
> `agents/critic_agent.py`, with a regression test
> (`tests/test_agents.py::test_critic_agent_survives_unparseable_llm_review`)
> that reproduces this exact `AttributeError` when the guard is removed. The
> numbers above are the *pre-fix* measurement and are left unedited; the batch
> has not been re-run since.

## Latency context

Latency is **not** uniform across the batch and should not be quoted as a single
flat number without context:

- Runs 1–7 (before rate-limiting): **~49–72 s**.
- Runs 9–15 (after Groq free-tier throttling kicked in): **~98–161 s**, because
  the Groq SDK transparently backs off and retries on 429s.

The **median of 70.6 s** is the headline figure; the spread reflects real
free-tier conditions on 2026-07-13, not a code change between runs.

## Honesty notes / what is NOT claimed

- **Completion rate measures *that* each agent returned non-empty output, not that the output is correct.** Several agents fall back to placeholder data on tool failure, so this rate is optimistic by design. The `tool fallbacks` column shows how many tool calls per run used a fallback source instead of a genuine result — that is the honest data-quality signal.
- **Budget adherence uses the system's own LLM-generated cost estimate**, not real booked prices. It answers "does the plan's stated estimate fit the budget," not "is the estimate accurate."
- **LLM-level retries are not separately counted.** JSON re-prompts (`invoke_llm_json`) and Groq SDK rate-limit retries do occur; a JSON re-prompt shows up as an extra LLM call in the token counts, but the harness cannot attribute which calls were retries. The only directly observed failure signal is the tool-fallback count.
- **Token counts come from Groq's API-reported usage** via the `UsageTracker` callback; they are exact, not tokenizer estimates.
- Latency is wall-clock and includes any network/rate-limit waits, so it reflects real free-tier conditions on the run date.
