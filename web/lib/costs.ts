import type { Budget, Plan, Requirements } from "./types";

/** How many people, nights and rooms a price is for. Counted the way
    reconcile_budget in agents/budget_agent.py counts them. */
export function party(trip: Requirements = {}) {
  const travellers = Math.max(trip.travelers ?? 1, 1);
  return {
    travellers,
    nights: trip.days ? Math.max(trip.days - 1, 1) : undefined,
    rooms: Math.ceil(travellers / 2),
  };
}

/** What a hotel costs for the whole stay, if we know how long that is. */
export function stayCost(perNight: number, trip?: Requirements) {
  const { nights, rooms } = party(trip);
  return perNight > 0 && nights ? perNight * nights * rooms : undefined;
}

/** The option the total is worked out from: the first one whose price gives
    that cost line. None before the supervisor has put real prices in. */
export function flightInTotal({ flight_options, budget_report, extracted_requirements }: Plan) {
  const { travellers } = party(extracted_requirements);
  return pricedAt(budget_report?.flight_cost, flight_options, (f) => f.estimated_price * travellers * 2);
}

export function hotelInTotal({ hotel_options, budget_report, extracted_requirements }: Plan) {
  return pricedAt(budget_report?.hotel_cost, hotel_options, (h) => stayCost(h.price_per_night, extracted_requirements));
}

const pricedAt = <T,>(line: number | undefined, options: T[] = [], cost: (option: T) => number | undefined) =>
  line ? options.findIndex((option) => cost(option) === line) : -1;

/**
 * The cost lines as shares of one bar. The bar is as long as the budget, or
 * the costs where they go over it; `limit` is then where the budget ends.
 */
export function costBar(budget: Budget) {
  const lines = ([
    ["flights", budget.flight_cost],
    ["hotel", budget.hotel_cost],
    ["food", budget.food_cost],
    ["transport", budget.transport_cost],
    ["activities", budget.activities_cost],
  ] as const).flatMap(([id, amount]) => (amount && amount > 0 ? [{ id, amount }] : []));
  const spent = lines.reduce((sum, { amount }) => sum + amount, 0);
  const limit = budget.user_budget ?? 0;
  const length = Math.max(spent, limit);
  return {
    lines: lines.map((line) => ({ ...line, share: line.amount / length, percent: Math.round((line.amount / spent) * 100) })),
    limit: limit > 0 && limit < spent ? limit / length : undefined,
  };
}

const TIME = /^\d{1,2}[:.]\d{2}(\s*[ap]\.?m\.?)?(\s*\(?\+\d\)?)?$/i;
const NOTHING = /^(unknown|n\/?a|none|-|not (given|available|specified))$/i;

/** One end of a flight. The agent gives a time or, without one, a place. */
export function flightEnd(text: string, city?: string): { time?: string; place?: string } {
  const words = text.trim();
  if (TIME.test(words)) return { time: words, place: city };
  return { place: !words || NOTHING.test(words) ? city : words };
}
