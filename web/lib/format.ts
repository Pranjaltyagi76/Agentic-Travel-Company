import { tripDates } from "./costs";
import { DEFAULT_PASSPORT } from "./countries";
import type { Limits, Requirements } from "./types";

const rupees = new Intl.NumberFormat("en-IN", {
  style: "currency",
  currency: "INR",
  maximumFractionDigits: 0,
});

export const money = (amount: number) => rupees.format(amount);

export const count = (n: number, one: string, many = `${one}s`) =>
  `${n} ${n === 1 ? one : many}`;

export const sentence = (text: string) =>
  text.charAt(0).toUpperCase() + text.slice(1);

/** "26.11°C" reads better as "26°C". */
export const temperature = (text: string) =>
  text.replace(/-?\d+\.\d+/, (n) => String(Math.round(Number(n))));

const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" });

/** "2027-03-10" → "10 Mar 2027" */
export const niceDate = (iso: string) => (Number.isNaN(Date.parse(iso)) ? iso : day.format(new Date(iso)));

function when(trip: Requirements) {
  const dates = tripDates(trip);
  if (dates && dates.back > dates.leave) return `${niceDate(dates.leave)} to ${niceDate(dates.back)}`;
  return trip.depart_date && `Leaving ${niceDate(trip.depart_date)}`;
}

/** What we understood from the request, for under the title. */
export function tripFacts(trip: Requirements = {}) {
  return [
    trip.origin && `From ${trip.origin}`,
    when(trip),
    trip.travelers && count(trip.travelers, "traveller"),
    trip.budget && `${money(trip.budget)} budget`,
    trip.passport && trip.passport !== DEFAULT_PASSPORT && `Passport: ${trip.passport}`,
    trip.food_preference && `${sentence(trip.food_preference)} food`,
    ...(trip.interests ?? []).map(sentence),
  ].filter(Boolean) as string[];
}

/** "https://www.example.com/x" → "example.com" */
export const siteOf = (url: string) => {
  try {
    return new URL(url).hostname.replace(/^www\./, "");
  } catch {
    return "";
  }
};

export function tripTitle(trip: Requirements | undefined) {
  if (!trip?.destination) return "Your trip";
  return trip.days
    ? `${count(trip.days, "day")} in ${trip.destination}`
    : `Trip to ${trip.destination}`;
}

const indiaTime = new Intl.DateTimeFormat("en-IN", {
  timeStyle: "short",
  timeZone: "Asia/Kolkata",
});

/** When daily limits reset, said the way our users read time. */
export function resetTime(iso?: string) {
  const date = new Date(iso ?? "");
  return Number.isNaN(date.getTime()) ? "tomorrow" : `${indiaTime.format(date)} India time`;
}

/** Why this person can't start a trip now, if they can't. */
export const tripLimit = ({ stopped, paused, trips_left }: Limits) =>
  stopped ? "stopped" : paused ? "everyone" : trips_left ? undefined : "trips";

/** What to tell someone a daily limit, or an admin, stopped. */
export function limitMessage(limit: string | undefined, resetsAt?: string) {
  const when = resetTime(resetsAt);
  switch (limit) {
    case "trips":
      return `You’ve used all of today’s new trips. You can plan more after ${when}.`;
    case "changes":
      return `You’ve used all of today’s changes. You can ask for more after ${when}, or approve the plan as it is.`;
    case "stopped":
      return "Planning is paused for everyone at the moment. Try again later; your trips are safe.";
    default:
      return `Planning is paused for everyone until ${when}: today’s free AI allowance is used up.`;
  }
}
