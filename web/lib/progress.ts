import { AGENTS, type AgentId } from "./agents";
import { count, money, sentence, temperature, tripTitle } from "./format";
import type { AgentEvent, Offer, Plan } from "./types";

/** Which agents have started or completed in the current round of work. */
export type Agents = Record<string, AgentEvent["status"]>;

/** `idle` agents have no part in this round of work, at least not yet. */
export type StationStatus = "idle" | "waiting" | "working" | "done";

export type Station = { status: StationStatus; note: string };

export type Stations = Record<AgentId, Station>;

/** A revision starts a new round, in which only some agents run again. */
export function applyEvent(agents: Agents, event: AgentEvent): Agents {
  const current =
    event.agent === "revision_agent" && event.status === "started" ? {} : agents;
  return { ...current, [event.agent]: event.status };
}

export const isRevision = (agents: Agents) => "revision_agent" in agents;

/** Where every agent stands, and what to say about it. */
export function stations(agents: Agents, plan: Plan): Stations {
  const ids = Object.keys(AGENTS) as AgentId[];
  return Object.fromEntries(
    ids.map((id) => {
      const status = statusOf(id, agents);
      return [id, { status, note: noteOf(id, status, agents, plan) }];
    }),
  ) as Stations;
}

function statusOf(id: AgentId, agents: Agents): StationStatus {
  const revising = isRevision(agents);
  if (id === "revision_agent") {
    if (!revising) return "idle";
    // It runs the other agents itself, so its own part is over once one starts.
    return agents[id] === "completed" || Object.keys(agents).length > 1 ? "done" : "working";
  }
  if (agents[id] === "completed") return "done";
  if (agents[id] === "started") return "working";
  const reviews = id === "supervisor_agent" || id === "critic_agent";
  return revising && !reviews ? "idle" : "waiting";
}

function noteOf(id: AgentId, status: StationStatus, agents: Agents, plan: Plan) {
  switch (status) {
    case "waiting":
      return "Waiting";
    case "working":
      return "Working…";
    case "done":
      return resultOf(id, plan) ?? "Done";
    case "idle":
      if (id === "revision_agent") return "If you ask for changes";
      if (id === "memory_agent" || id === "planner_agent") return "Not needed";
      // Until the changes are all made, it may still be asked to run.
      return agents.revision_agent === "completed" ? "Unchanged" : "No change so far";
  }
}

/** One line on what is happening right now. */
export function headline(all: Stations) {
  const working = (Object.keys(all) as AgentId[]).filter((id) => all[id].status === "working");
  if (!working.length) {
    return Object.values(all).some(({ status }) => status === "done")
      ? "Handing over to the next agent."
      : "The agents are getting ready.";
  }
  return working.length === 1
    ? `The ${AGENTS[working[0]].name} agent is working.`
    : `${working.length} agents are working side by side.`;
}

function cheapest(prices: number[]) {
  const known = prices.filter((price) => price > 0);
  return known.length ? ` from ${money(Math.min(...known))}` : "";
}

export function resultOf(id: AgentId, plan: Plan): string | undefined {
  const flights = plan.flight_options ?? [];
  const hotels = plan.hotel_options ?? [];
  switch (id) {
    case "memory_agent":
      return "Past trips checked";
    case "planner_agent":
      return tripTitle(plan.extracted_requirements);
    case "budget_agent": {
      const total = plan.budget_report?.estimated_trip_cost;
      return total ? `About ${money(total)}` : undefined;
    }
    case "itinerary_agent":
      return plan.itinerary?.length
        ? `${count(plan.itinerary.length, "day")} planned`
        : "Nothing found";
    case "flight_agent":
      return flights.length
        ? count(flights.length, "option") + cheapest(flights.map((f) => f.estimated_price))
        : "Nothing found";
    case "hotel_agent":
      return hotels.length
        ? count(hotels.length, "option") + cheapest(hotels.map((h) => h.price_per_night))
        : "Nothing found";
    case "visa_agent":
      return plan.visa_report?.visa_required ? "Visa needed" : "No visa needed";
    case "weather_agent": {
      const { temperature: degrees, condition } = plan.weather_report ?? {};
      return [degrees && temperature(degrees), condition && condition.toLowerCase()]
        .filter(Boolean)
        .map((text, i) => (i ? text : sentence(String(text))))
        .join(", ") || undefined;
    }
    case "deals_agent": {
      const offers = findOffers(plan.deals_report?.offers);
      return offers.length ? `${count(offers.length, "offer")} found` : "Nothing found";
    }
    case "supervisor_agent":
      switch (plan.supervisor_report?.remarks?.length) {
        case undefined:
          return "Plan checked";
        case 0:
          return "Everything checks out";
        default:
          return `${count(plan.supervisor_report!.remarks!.length, "problem")} found`;
      }
    case "critic_agent":
      return criticScore(plan) === undefined ? "Plan reviewed" : `Scored ${criticScore(plan)} out of 100`;
    case "revision_agent":
      return "Changes understood";
  }
}

/** The critic's score, if it gave a sensible one: it comes from the AI. */
export function criticScore(plan: Plan): number | undefined {
  const score = plan.critic_report?.critic_score;
  return typeof score === "number" && score >= 0 && score <= 100 ? Math.round(score) : undefined;
}

/** Only offers that point at a real web page. */
export const findOffers = (offers: Offer[] = []) =>
  offers.filter((offer) => /^https?:\/\//.test(offer.url ?? ""));
