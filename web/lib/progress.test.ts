import { expect, test } from "vitest";

import { applyEvent, steps, type Agents } from "./progress";
import type { AgentEvent } from "./types";

const play = (...events: [string, AgentEvent["status"]][]) =>
  events.reduce<Agents>((agents, [agent, status]) => applyEvent(agents, { agent, status }), {});

const summary = (agents: Agents, plan = {}) =>
  Object.fromEntries(steps(agents, plan).map((step) => [step.id, step.status]));

test("a step is done only when all its agents are", () => {
  const half = play(["memory_agent", "completed"]);
  expect(summary(half).request).toBe("working");
  expect(summary(half).flights).toBe("waiting");
  expect(summary(applyEvent(half, { agent: "planner_agent", status: "completed" })).request).toBe("done");
});

test("a finished step says what it found", () => {
  const agents = play(["hotel_agent", "completed"], ["flight_agent", "completed"]);
  const hotel = { hotel_name: "H", location: "", rating: 0 };
  const found = steps(agents, {
    hotel_options: [
      { ...hotel, price_per_night: 0 },
      { ...hotel, price_per_night: 150000 },
    ],
    flight_options: [],
  });
  // An unknown price of 0 must not be shown as the cheapest.
  expect(found.find((s) => s.id === "hotels")?.result).toBe("2 options from ₹1,50,000");
  expect(found.find((s) => s.id === "flights")?.result).toBe("Nothing found");
});

test("a revision shows only the work being redone", () => {
  const firstRound = play(["planner_agent", "completed"], ["visa_agent", "completed"]);
  let agents = applyEvent(firstRound, { agent: "revision_agent", status: "started" });
  expect(summary(agents)).toEqual({ changes: "working", checks: "waiting" });

  agents = applyEvent(agents, { agent: "hotel_agent", status: "started" });
  expect(summary(agents)).toEqual({ changes: "done", hotels: "working", checks: "waiting" });
});
