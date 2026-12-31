import { expect, test } from "vitest";

import { AGENTS, RESEARCH } from "@/lib/agents";
import { applyEvent, stations, type Agents } from "@/lib/progress";
import type { AgentEvent, Plan } from "@/lib/types";

import { PLANNING, planAfter, REVISION } from "./sample-trip.mjs";

type Step = { at: number; event: AgentEvent };

const play = (script: Step[], agents: Agents = {}) =>
  script.reduce((all, { event }) => applyEvent(all, event), agents);

test("the sample trip runs every agent to the end", () => {
  const planning = PLANNING as Step[];
  const first = stations(play(planning), planAfter(planning) as Plan);
  const { revision_agent: unused, ...others } = first;
  expect(unused.status).toBe("idle");
  expect(Object.values(others).every(({ status }) => status === "done")).toBe(true);

  const changed = play(REVISION as Step[], play(planning));
  expect(RESEARCH.filter((agent) => agent in changed)).toEqual([
    "budget_agent", "flight_agent", "hotel_agent", "itinerary_agent",
  ]);
  expect(Object.values(changed).every((status) => status === "completed")).toBe(true);
  expect(Object.keys({ ...play(planning), ...changed }).sort()).toEqual(Object.keys(AGENTS).sort());
});
