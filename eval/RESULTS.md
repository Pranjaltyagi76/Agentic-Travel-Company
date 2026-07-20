# AI Travel Company — Measured Evaluation Results

_Generated: 2026-07-20T15:08:57.330649+00:00_

Ran the full multi-agent workflow on **15 varied trip requests** (see `testset.json`). **15** completed without an exception; **0** raised an exception.

Every number below is observed at runtime, not estimated. See `run_eval.py` for exactly how each is measured.

## Medians (runs that completed)

| Metric | Median |
|---|---|
| End-to-end latency (s) | 81.43 |
| LLM calls per itinerary | 10 |
| Total tokens per itinerary | 16227 |
| Input tokens per itinerary | 13675 |
| Output tokens per itinerary | 3012 |
| Tool fallbacks per run | 1 |

## Rates (runs that completed)

| Metric | Value | Definition |
|---|---|---|
| Completion rate | 100.0% | all 7 research agents returned non-empty output |
| Budget adherence | 86.7% | final estimated cost <= user's stated budget |
| Structural validity | 100.0% | itinerary has exactly one entry per requested day |

## Full per-run table

| id | destination | days | budget (₹) | latency s | LLM calls | tokens | 7/7 | est. cost (₹) | within budget | itin days | struct ok | tool fallbacks | exception |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | Paris | 6 | 300000 | 17.09 | 9 | 14691 | yes | 280000 | yes | 6/6 | yes | 0/6 | — |
| 2 | Goa | 5 | 40000 | 63.89 | 9 | 16523 | yes | 38000 | yes | 5/5 | yes | 0/6 | — |
| 3 | Tokyo | 10 | 800000 | 76.39 | 10 | 17497 | yes | 650000 | yes | 10/10 | yes | 1/6 | — |
| 4 | Dubai | 4 | 250000 | 40.45 | 10 | 16227 | yes | 180000 | yes | 4/4 | yes | 0/6 | — |
| 5 | Bali | 7 | 400000 | 61.95 | 10 | 17156 | yes | 650000 | no | 7/7 | yes | 0/6 | — |
| 6 | Jaipur | 3 | 25000 | 61.03 | 12 | 17230 | yes | 28000 | no | 3/3 | yes | 0/6 | — |
| 7 | Rome | 14 | 1000000 | 81.43 | 11 | 18887 | yes | 800000 | yes | 14/14 | yes | 0/6 | — |
| 8 | Bangkok | 5 | 150000 | 46.67 | 11 | 18135 | yes | 90000 | yes | 5/5 | yes | 1/6 | — |
| 9 | Kerala | 8 | 200000 | 145.72 | 11 | 15234 | yes | 48000 | yes | 8/8 | yes | 2/6 | — |
| 10 | Singapore | 4 | 300000 | 146.74 | 9 | 14268 | yes | 120000 | yes | 4/4 | yes | 2/6 | — |
| 11 | Manali | 6 | 80000 | 177.67 | 11 | 20100 | yes | 55000 | yes | 6/6 | yes | 1/6 | — |
| 12 | Istanbul | 9 | 500000 | 123.79 | 9 | 12146 | yes | 54000 | yes | 9/9 | yes | 3/6 | — |
| 13 | Barcelona | 3 | 200000 | 144.65 | 9 | 13214 | yes | 150000 | yes | 3/3 | yes | 1/6 | — |
| 14 | Sydney | 12 | 1200000 | 120.28 | 9 | 13898 | yes | 72000 | yes | 12/12 | yes | 1/6 | — |
| 15 | New York | 7 | 600000 | 110.9 | 9 | 10755 | yes | 42000 | yes | 7/7 | yes | 2/6 | — |

## Per-agent completion detail

| Agent | Runs returning output | Rate |
|---|---|---|
| Budget Agent | 15/15 | 100.0% |
| Flight Agent | 15/15 | 100.0% |
| Hotel Agent | 15/15 | 100.0% |
| Visa Agent | 15/15 | 100.0% |
| Weather Agent | 15/15 | 100.0% |
| Deals Agent | 15/15 | 100.0% |
| Itinerary Agent | 15/15 | 100.0% |

## Honesty notes / what is NOT claimed

- **Completion rate measures *that* each agent returned non-empty output, not that the output is correct.** Several agents fall back to placeholder data on tool failure, so this rate is optimistic by design. The `tool fallbacks` column shows how many tool calls per run used a fallback source instead of a genuine result — that is the honest data-quality signal.
- **Budget adherence uses the system's own LLM-generated cost estimate**, not real booked prices. It answers "does the plan's stated estimate fit the budget," not "is the estimate accurate."
- **LLM-level retries are not separately counted.** JSON re-prompts (`invoke_llm_json`) and Groq SDK rate-limit retries do occur; a JSON re-prompt shows up as an extra LLM call in the token counts, but the harness cannot attribute which calls were retries. The only directly observed failure signal is the tool-fallback count.
- **Token counts come from Groq's API-reported usage** via the `UsageTracker` callback; they are exact, not tokenizer estimates.
- Latency is wall-clock and includes any network/rate-limit waits, so it reflects real free-tier conditions on the run date.
