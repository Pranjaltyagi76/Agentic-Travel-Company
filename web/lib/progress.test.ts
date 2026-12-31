import { expect, test } from "vitest";

import { applyEvent, headline, stations, type Agents } from "./progress";
import type { AgentEvent } from "./types";

const play = (...events: [string, AgentEvent["status"]][]) =>
  events.reduce<Agents>((agents, [agent, status]) => applyEvent(agents, { agent, status }), {});

test("a first plan runs every agent but the revision one", () => {
  const agents = play(
    ["memory_agent", "completed"], ["planner_agent", "completed"],
    ["flight_agent", "started"], ["hotel_agent", "started"],
  );
  const all = stations(agents, { extracted_requirements: { destination: "Goa", days: 3 } });
  expect(all.planner_agent).toEqual({ status: "done", note: "3 days in Goa" });
  expect(all.flight_agent.status).toBe("working");
  expect(all.critic_agent.status).toBe("waiting");
  expect(all.revision_agent.status).toBe("idle");
  expect(headline(all)).toBe("2 agents are working side by side.");
  expect(headline(stations({}, {}))).toBe("The agents are getting ready.");
});

test("a finished agent says what it found", () => {
  const agents = play(["hotel_agent", "completed"], ["flight_agent", "completed"], ["deals_agent", "completed"]);
  const hotel = { hotel_name: "H", location: "", rating: 0 };
  const offer = { platform: "", title: "", coupon: "", description: "", expiry: "" };
  const all = stations(agents, {
    hotel_options: [
      { ...hotel, price_per_night: 0 },
      { ...hotel, price_per_night: 150000 },
    ],
    flight_options: [],
    deals_report: { offers: [{ ...offer, url: "https://example.com" }, { ...offer, url: "" }] },
  });
  // An unknown price of 0 must not be shown as the cheapest.
  expect(all.hotel_agent.note).toBe("2 options from ₹1,50,000");
  expect(all.flight_agent.note).toBe("Nothing found");
  // An offer without a page isn't shown in the plan, so it isn't counted.
  expect(all.deals_agent.note).toBe("1 offer found");
});

test("a change lights up only the agents it runs", () => {
  const first = play(["planner_agent", "completed"], ["visa_agent", "completed"]);
  let agents = applyEvent(first, { agent: "revision_agent", status: "started" });
  let all = stations(agents, {});
  expect(all.revision_agent.status).toBe("working");
  expect(all.visa_agent).toEqual({ status: "idle", note: "No change so far" });

  expect(all.planner_agent.note).toBe("Not needed");

  // The revision agent stays "started" while it runs the others.
  agents = applyEvent(agents, { agent: "hotel_agent", status: "started" });
  all = stations(agents, {});
  expect(all.revision_agent.status).toBe("done");
  expect(headline(all)).toBe("The Hotels agent is working.");

  agents = applyEvent(agents, { agent: "revision_agent", status: "completed" });
  all = stations(agents, {});
  expect(all.visa_agent.note).toBe("Unchanged");
  expect(all.supervisor_agent.status).toBe("waiting");

  agents = applyEvent(agents, { agent: "hotel_agent", status: "completed" });
  expect(headline(stations(agents, {}))).toBe("Handing over to the next agent.");
});
