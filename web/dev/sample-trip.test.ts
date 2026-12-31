import { expect, test } from "vitest";

import { AGENTS } from "@/lib/agents";
import { applyEvent, steps, type Agents } from "@/lib/progress";
import type { AgentEvent, Plan } from "@/lib/types";

import { PLANNING, planAfter, REVISION } from "./sample-trip.mjs";

type Step = { at: number; event: AgentEvent };

const play = (script: Step[], agents: Agents = {}) =>
  script.reduce((all, { event }) => applyEvent(all, event), agents);

test("the sample trip runs every agent and finishes every step", () => {
  const planning = PLANNING as Step[];
  const planned = play(planning);
  expect(steps(planned, planAfter(planning) as Plan).every((step) => step.status === "done")).toBe(true);

  const changed = play(REVISION as Step[], planned);
  expect(steps(changed, {}).every((step) => step.status === "done")).toBe(true);
  expect(Object.keys({ ...planned, ...changed }).sort()).toEqual(Object.keys(AGENTS).sort());
});
