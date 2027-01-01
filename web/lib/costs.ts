import { addDays } from "./details";
import type { Bookings, Budget, Flight, Plan, Requirements } from "./types";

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

/** The first and last day of the trip and the day the hotel stay ends, as
    YYYY-MM-DD. Undefined unless we know both the date and the length. */
export function tripDates(trip: Requirements = {}) {
  const { depart_date: leave, days } = trip;
  if (!leave || !days || Number.isNaN(Date.parse(leave))) return undefined;
  return {
    leave,
    back: addDays(leave, days - 1),
    checkout: addDays(leave, party(trip).nights ?? 1),
  };
}

/** What one adult pays to go and come back. */
export const returnFare = ({ estimated_price, round_trip }: Flight) => estimated_price * (round_trip ? 1 : 2);

/** The costs with what was really paid in place of those estimates. */
export function withBookings(budget: Budget | undefined, bookings: Bookings = {}) {
  if (!budget?.estimated_trip_cost) return budget;
  const paid = { ...budget };
  for (const [line, booking] of [["flight_cost", bookings.flight], ["hotel_cost", bookings.hotel]] as const) {
    if (!booking) continue;
    paid.estimated_trip_cost = paid.estimated_trip_cost! + booking.paid - (paid[line] ?? 0);
    paid[line] = booking.paid;
  }
  return paid;
}

/** What a hotel costs for the whole stay, if we know how long that is. */
export function stayCost(perNight: number, trip?: Requirements) {
  const { nights, rooms } = party(trip);
  return perNight > 0 && nights ? perNight * nights * rooms : undefined;
}

/** The option the total is worked out from: the one the owner picked, or else
    the first one whose price gives that cost line. None before the supervisor has put real prices in. */
export function flightInTotal({ flight_options, budget_report, extracted_requirements, chosen }: Plan) {
  const { travellers } = party(extracted_requirements);
  return pricedAt(budget_report?.flight_cost, flight_options, (f) => returnFare(f) * travellers, chosen?.flight);
}

export function hotelInTotal({ hotel_options, budget_report, extracted_requirements, chosen }: Plan) {
  return pricedAt(budget_report?.hotel_cost, hotel_options, (h) => stayCost(h.price_per_night, extracted_requirements), chosen?.hotel);
}

function pricedAt<T>(
  line: number | undefined, options: T[] = [], cost: (option: T) => number | undefined, picked = -1,
) {
  if (!line) return -1;
  // Two options can cost the same, so the pick goes first. Once one is
  // booked the line is what was paid, and no option gives it.
  if (options[picked] && cost(options[picked]) === line) return picked;
  return options.findIndex((option) => cost(option) === line);
}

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
