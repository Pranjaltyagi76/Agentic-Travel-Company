import { party, tripDates } from "./costs";
import { today } from "./details";
import type { Requirements } from "./types";

// Plain searches on other sites, filled in with the trip. They need no key and
// earn us nothing. Both formats were checked against the live sites on
// 1 January 2027; neither site documents them, so check again if they break.

/** The trip's dates, while they can still be booked. */
export function bookableDates(trip: Requirements, now = today()) {
  const dates = tripDates(trip);
  return dates && dates.leave >= now ? dates : undefined;
}

/** Google Flights, for everyone, there and back; for one airline if given. */
export function flightsUrl(trip: Requirements = {}, airline?: string) {
  if (!trip.destination) return undefined;
  const { travellers } = party(trip);
  const dates = bookableDates(trip);
  const words = [
    airline && airline !== "Unknown" && airline,
    "flights",
    trip.origin && `from ${trip.origin}`,
    `to ${trip.destination}`,
    dates && `on ${dates.leave} through ${dates.back}`,
    `for ${travellers} ${travellers === 1 ? "adult" : "adults"}`,
  ];
  return `https://www.google.com/travel/flights?${new URLSearchParams({
    q: words.filter(Boolean).join(" "),
    curr: "INR",
  })}`;
}

/** Booking.com, for one hotel or for the whole place. */
export function hotelsUrl(trip: Requirements = {}, hotel?: string) {
  if (!trip.destination) return undefined;
  const { travellers, rooms } = party(trip);
  const dates = bookableDates(trip);
  return `https://www.booking.com/searchresults.html?${new URLSearchParams({
    ss: [hotel, trip.destination].filter(Boolean).join(", "),
    ...(dates && { checkin: dates.leave, checkout: dates.checkout }),
    group_adults: String(travellers),
    no_rooms: String(rooms),
    group_children: "0",
    selected_currency: "INR",
  })}`;
}
