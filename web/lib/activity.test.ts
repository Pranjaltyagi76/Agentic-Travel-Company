import { expect, test } from "vitest";

import { addEntry, clock, duration, feed, sourceOf, timingOf, type Entry } from "./activity";
import type { AgentEvent, Plan } from "./types";

const play = (events: AgentEvent[], plan: Plan = {}) =>
  events.reduce<Entry[]>((log, event) => addEntry(log, event, plan), []);

test("the feed tells what happened, newest first", () => {
  const log = play(
    [
      { agent: "planner_agent", status: "started", at: 100 },
      { agent: "planner_agent", status: "completed", at: 102.5 },
      { agent: "flight_agent", status: "started", at: 102.5 },
      { agent: "hotel_agent", status: "started", at: 102.5 },
      { agent: "flight_agent", status: "completed", at: 118, source: "LLM" },
      // Repeated after a cut-off.
      { agent: "flight_agent", status: "completed" },
      { agent: "an_agent_from_the_future", status: "started", at: 119 },
    ],
    { extracted_requirements: { destination: "Goa", days: 3 } },
  );
  expect(feed(log).map(({ text, detail, after }) => [text, detail, after])).toEqual([
    ["Flights finished", "Nothing found · 16 seconds", 18],
    ["Flights and Hotels started side by side", undefined, 2.5],
    ["Planner finished", "3 days in Goa · 2.5 seconds", 2.5],
    ["Planner started", undefined, 0],
  ]);
  expect(sourceOf(log, "flight_agent")).toBe("LLM");
  expect(timingOf(log, "hotel_agent")).toEqual({ after: 2.5, took: undefined });
});

test("a change starts a new log, and only the reading counts as the revision's time", () => {
  const log = play([
    { agent: "critic_agent", status: "completed", at: 90 },
    { agent: "revision_agent", status: "started", at: 200 },
    { agent: "hotel_agent", status: "started", at: 202 },
    { agent: "hotel_agent", status: "completed", at: 210 },
    { agent: "revision_agent", status: "completed", at: 210 },
  ]);
  expect(log).toHaveLength(4);
  expect(timingOf(log, "revision_agent").took).toBe(2);
  expect(feed(log)[0].text).toBe("All your changes are made");
});

test("plans from before times were recorded still have a feed", () => {
  const log = play([
    { agent: "visa_agent", status: "started" },
    { agent: "visa_agent", status: "completed" },
  ]);
  expect(feed(log)[0]).toMatchObject({ text: "Visa finished", detail: "No visa needed", after: undefined });
  expect(timingOf(log, "visa_agent")).toEqual({});
});

test("times read naturally", () => {
  expect([duration(3.42), duration(9.97), duration(59.7), duration(65)]).toEqual([
    "3.4 seconds", "10 seconds", "1 min 0 sec", "1 min 5 sec",
  ]);
  expect(clock(67.9)).toBe("1:07");
});
