import { expect, test } from "vitest";

import { lengthOf, momentOf, pacing, toRounds } from "./story";
import type { AgentEvent } from "./types";

const FIRST: AgentEvent[] = [
  { agent: "planner_agent", status: "started", at: 100 },
  { agent: "planner_agent", status: "completed", at: 102, data: { extracted_requirements: { destination: "Goa", days: 3 } } },
  { agent: "hotel_agent", status: "started", at: 102 },
  { agent: "hotel_agent", status: "completed", at: 110, data: { hotel_options: [] } },
];
const CHANGE: AgentEvent[] = [
  { agent: "revision_agent", status: "started", at: 500 },
  { agent: "hotel_agent", status: "started", at: 501 },
  { agent: "hotel_agent", status: "completed", at: 505, data: { hotel_options: [] } },
  {
    agent: "revision_agent", status: "completed", at: 505,
    data: { extracted_requirements: { destination: "Goa", days: 2 }, revision_history: [{ comments: "2 days" }] },
  },
];

test("each change is a round of its own, on top of the plan before it", () => {
  const [first, change, ...rest] = toRounds([...FIRST, ...CHANGE]);
  expect(rest).toEqual([]);
  expect(first.asked).toBeUndefined();
  expect(change.asked).toBe("2 days");
  expect(lengthOf(first)).toBe(10);

  const start = momentOf(change, 1);
  expect(start.agents).toEqual({ revision_agent: "started" });
  expect(start.plan.extracted_requirements?.days).toBe(3);
  const end = momentOf(change, change.events.length);
  expect(end.plan.extracted_requirements?.days).toBe(2);
  expect(end.log).toHaveLength(4);
  expect(momentOf(first, 0).agents).toEqual({});
});

test("a change that was cut off and ran again is told once", () => {
  const rounds = toRounds([...FIRST, ...CHANGE.slice(0, 2), ...CHANGE]);
  expect(rounds).toHaveLength(2);
  expect(rounds[1].events).toHaveLength(4);
});

test("playback keeps the rhythm but never drags", () => {
  const waits = pacing({ events: [...FIRST, { agent: "critic_agent", status: "started", at: 9000 }], before: {} });
  expect(waits).toHaveLength(5);
  expect(Math.max(...waits)).toBeLessThanOrEqual(1800);
  expect(Math.min(...waits)).toBeGreaterThan(0);
  const untimed = pacing({ events: FIRST.map((event) => ({ ...event, at: undefined })), before: {} });
  expect(new Set(untimed.slice(1)).size).toBe(1);
  expect(toRounds([])).toEqual([]);
});
