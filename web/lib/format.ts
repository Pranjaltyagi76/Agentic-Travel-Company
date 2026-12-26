import type { Requirements } from "./types";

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

/** What we understood from the request, for under the title. */
export function tripFacts(trip: Requirements = {}) {
  return [
    trip.origin && `From ${trip.origin}`,
    trip.depart_date && `Leaving ${trip.depart_date}`,
    trip.travelers && count(trip.travelers, "traveller"),
    trip.budget && `${money(trip.budget)} budget`,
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

/** What to tell someone a daily limit stopped. */
export function limitMessage(limit: string | undefined, resetsAt?: string) {
  const when = resetTime(resetsAt);
  switch (limit) {
    case "trips":
      return `You’ve used all of today’s new trips. You can plan more after ${when}.`;
    case "changes":
      return `You’ve used all of today’s changes. You can ask for more after ${when}, or approve the plan as it is.`;
    default:
      return `Planning is paused for everyone until ${when}: today’s free AI allowance is used up.`;
  }
}
