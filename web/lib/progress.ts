import { count, money, sentence, temperature, tripTitle } from "./format";
import type { AgentEvent, Plan } from "./types";

/** Which agents have started or completed in the current round of work. */
export type Agents = Record<string, AgentEvent["status"]>;

export type StepStatus = "waiting" | "working" | "done";

export type Step = {
  id: string;
  label: string;
  status: StepStatus;
  result?: string;
};

const STEPS = [
  { id: "request", label: "Your request", agents: ["memory_agent", "planner_agent"] },
  { id: "budget", label: "Costs", agents: ["budget_agent"] },
  { id: "itinerary", label: "Day-by-day plan", agents: ["itinerary_agent"] },
  { id: "flights", label: "Flights", agents: ["flight_agent"] },
  { id: "hotels", label: "Hotels", agents: ["hotel_agent"] },
  { id: "visa", label: "Visa rules", agents: ["visa_agent"] },
  { id: "weather", label: "Weather", agents: ["weather_agent"] },
  { id: "checks", label: "Final checks", agents: ["supervisor_agent", "critic_agent"] },
];

/** A revision starts a new round, in which only some agents run again. */
export function applyEvent(agents: Agents, event: AgentEvent): Agents {
  const current =
    event.agent === "revision_agent" && event.status === "started" ? {} : agents;
  return { ...current, [event.agent]: event.status };
}

function statusOf(agents: Agents, names: string[]): StepStatus {
  if (names.every((name) => agents[name] === "completed")) return "done";
  return names.some((name) => name in agents) ? "working" : "waiting";
}

export function steps(agents: Agents, plan: Plan): Step[] {
  const all = STEPS.map(({ id, label, agents: names }) => {
    const status = statusOf(agents, names);
    return {
      id,
      label,
      status,
      result: status === "done" ? resultOf(id, plan) : undefined,
    };
  });
  if (!("revision_agent" in agents)) return all;

  const redone = all.filter(
    (step) =>
      step.id === "checks" || (step.id !== "request" && step.status !== "waiting"),
  );
  const understood =
    agents.revision_agent === "completed" || Object.keys(agents).length > 1;
  return [
    { id: "changes", label: "Your changes", status: understood ? "done" : "working" },
    ...redone,
  ];
}

function cheapest(prices: number[]) {
  const known = prices.filter((price) => price > 0);
  return known.length ? ` from ${money(Math.min(...known))}` : "";
}

function resultOf(id: string, plan: Plan): string | undefined {
  const flights = plan.flight_options ?? [];
  const hotels = plan.hotel_options ?? [];
  switch (id) {
    case "request":
      return tripTitle(plan.extracted_requirements);
    case "budget": {
      const total = plan.budget_report?.estimated_trip_cost;
      return total ? `About ${money(total)}` : undefined;
    }
    case "itinerary":
      return plan.itinerary?.length
        ? `${count(plan.itinerary.length, "day")} planned`
        : "Nothing found";
    case "flights":
      return flights.length
        ? count(flights.length, "option") + cheapest(flights.map((f) => f.estimated_price))
        : "Nothing found";
    case "hotels":
      return hotels.length
        ? count(hotels.length, "option") + cheapest(hotels.map((h) => h.price_per_night))
        : "Nothing found";
    case "visa":
      return plan.visa_report?.visa_required ? "Visa needed" : "No visa needed";
    case "weather": {
      const { temperature: degrees, condition } = plan.weather_report ?? {};
      return [degrees && temperature(degrees), condition && condition.toLowerCase()]
        .filter(Boolean)
        .map((text, i) => (i ? text : sentence(String(text))))
        .join(", ") || undefined;
    }
  }
}
