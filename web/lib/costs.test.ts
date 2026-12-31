import { expect, test } from "vitest";

import { costBar, flightEnd, flightInTotal, hotelInTotal, stayCost } from "./costs";
import type { Plan } from "./types";

test("a flight's ends can be times, places or missing", () => {
  expect(flightEnd("05:55", "Delhi")).toEqual({ time: "05:55", place: "Delhi" });
  expect(flightEnd("5:55 PM", "Delhi")).toEqual({ time: "5:55 PM", place: "Delhi" });
  expect(flightEnd("00:35 (+1)")).toEqual({ time: "00:35 (+1)", place: undefined });
  expect(flightEnd("New Delhi (DEL)", "Delhi")).toEqual({ place: "New Delhi (DEL)" });
  expect(flightEnd("Unknown", "Delhi")).toEqual({ place: "Delhi" });
  expect(flightEnd("N/A")).toEqual({ place: undefined });
});

test("the options behind the total are found only once it uses their prices", () => {
  const plan: Plan = {
    extracted_requirements: { days: 5, travelers: 3 },
    flight_options: [
      { airline: "A", departure: "", arrival: "", estimated_price: 9000 },
      { airline: "B", departure: "", arrival: "", estimated_price: 8000 },
    ],
    hotel_options: [{ hotel_name: "H", location: "", price_per_night: 1000, rating: 0 }],
    budget_report: { flight_cost: 48000, hotel_cost: 8000 },
  };
  expect(flightInTotal(plan)).toBe(1);
  expect(hotelInTotal(plan)).toBe(0);
  expect(flightInTotal({ ...plan, budget_report: { flight_cost: 50000 } })).toBe(-1);
  expect(flightInTotal({})).toBe(-1);
  expect(stayCost(1000, { travelers: 2 })).toBeUndefined();
});

test("the bar is as long as the budget, or the costs where they pass it", () => {
  const under = costBar({ user_budget: 200, flight_cost: 60, hotel_cost: 40, food_cost: 0 });
  expect(under.lines).toEqual([
    { id: "flights", amount: 60, share: 0.3, percent: 60 },
    { id: "hotel", amount: 40, share: 0.2, percent: 40 },
  ]);
  expect(under.limit).toBeUndefined();
  expect(costBar({ user_budget: 50, flight_cost: 60, hotel_cost: 40 }).limit).toBe(0.5);
  expect(costBar({ flight_cost: 60 }).lines[0].share).toBe(1);
  expect(costBar({}).lines).toEqual([]);
});
