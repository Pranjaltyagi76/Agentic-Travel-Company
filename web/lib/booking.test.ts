import { expect, test } from "vitest";

import { flightsUrl, hotelsUrl } from "./booking";
import { returnFare, tripDates, withBookings } from "./costs";
import { addDays, filledIn, NO_DETAILS, problemWith, today } from "./details";
import { tripFacts } from "./format";

const leave = addDays(today(), 60);
const trip = { origin: "Delhi", destination: "Bali", depart_date: leave, days: 5, travelers: 3 };
const query = (url?: string) => Object.fromEntries(new URL(url!).searchParams);

test("booking links carry the trip", () => {
  expect(query(flightsUrl(trip, "IndiGo")).q).toBe(
    `IndiGo flights from Delhi to Bali on ${leave} through ${addDays(leave, 4)} for 3 adults`,
  );
  expect(query(hotelsUrl(trip, "Palm & Sea"))).toMatchObject({
    ss: "Palm & Sea, Bali", checkin: leave, checkout: addDays(leave, 4), group_adults: "3", no_rooms: "2",
  });
});

test("booking links leave out what isn't known or has passed", () => {
  expect(query(flightsUrl({ destination: "Goa" }, "Unknown")).q).toBe("flights to Goa for 1 adult");
  expect(query(hotelsUrl({ ...trip, depart_date: "2020-01-01" })).checkin).toBeUndefined();
  expect(query(hotelsUrl({ ...trip, days: undefined })).checkin).toBeUndefined();
  expect(flightsUrl({})).toBeUndefined();
  // A day trip still needs a night on a hotel site.
  expect(tripDates({ ...trip, days: 1 })).toEqual({ leave, back: leave, checkout: addDays(leave, 1) });
});

test("fares are compared there and back", () => {
  const flight = { airline: "A", departure: "", arrival: "", estimated_price: 100 };
  expect(returnFare(flight)).toBe(200);
  expect(returnFare({ ...flight, round_trip: true })).toBe(100);
});

test("what was paid replaces the estimate", () => {
  const budget = { estimated_trip_cost: 1000, flight_cost: 600, hotel_cost: 300, food_cost: 100 };
  expect(withBookings(budget, { flight: { name: "A", paid: 500 }, hotel: { name: "H", paid: 350 } }))
    .toEqual({ estimated_trip_cost: 950, flight_cost: 500, hotel_cost: 350, food_cost: 100 });
  expect(withBookings(budget)).toEqual(budget);
  expect(withBookings(undefined, {})).toBeUndefined();
});

test("trip details are checked before they're sent", () => {
  const now = "2027-01-10";
  const wrong = (details: object) => problemWith({ ...NO_DETAILS, ...details }, now)?.field;
  expect(wrong({})).toBeUndefined();
  expect(wrong({ depart_date: "2027-01-09" })).toBe("depart_date");
  expect(wrong({ return_date: "2027-01-12" })).toBe("depart_date");
  expect(wrong({ depart_date: "2027-01-12", return_date: "2027-01-11" })).toBe("return_date");
  expect(wrong({ depart_date: "2027-01-12", return_date: "2027-02-10" })).toBeUndefined();
  expect(wrong({ depart_date: "2027-01-12", return_date: "2027-02-11" })).toBe("return_date");
  for (const travelers of ["0", "10", "1.5"]) expect(wrong({ travelers })).toBe("travelers");
  expect(filledIn({ ...NO_DETAILS, travelers: "2" })).toEqual({ travelers: 2 });
});

test("the sign says when the trip is", () => {
  expect(tripFacts({ depart_date: "2027-03-10", days: 5 })).toEqual(["10 Mar 2027 to 14 Mar 2027"]);
  expect(tripFacts({ depart_date: "2027-03-10", passport: "Nepal" })).toEqual(["Leaving 10 Mar 2027", "Passport: Nepal"]);
});
