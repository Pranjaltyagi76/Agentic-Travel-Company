import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AccountProvider } from "@/lib/account";
import { addDays, today } from "@/lib/details";

import { RequestForm } from "./RequestForm";
import { SharedTrip } from "./SharedTrip";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));
vi.mock("./TripMap", () => ({ TripMap: () => null }));

const TRIP = "b".repeat(32);
const plan = {
  extracted_requirements: { destination: "Goa", origin: "Delhi", days: 3, travelers: 2 },
  budget_report: { estimated_trip_cost: 24000, flight_cost: 20000, hotel_cost: 4000, budget_reason: "Why." },
  flight_source: "Tavily + LLM",
  flight_options: [{ airline: "Cheap Air", departure: "", arrival: "", estimated_price: 5000 }],
  hotel_source: "Dummy",
  hotel_options: [{ hotel_name: "Goa Grand", location: "Goa", price_per_night: 2000, rating: 4.5 }],
};
let sent: { url: string; method: string; body: unknown }[];
let mine: boolean;
let broken: boolean;

beforeEach(() => {
  sent = [];
  mine = true;
  broken = false;
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    const body = init.body ? JSON.parse(String(init.body)) : undefined;
    if (method !== "GET") sent.push({ url, method, body });
    if (broken && method !== "GET") return new Response("{}", { status: 500 });
    const answer = url === "/api/me"
      ? { signin_available: true, trips_per_day: 3, user: { name: "A", email: "a@example.com" }, limits: null }
      : method === "PUT" ? { flight: body }
      : method === "DELETE" ? {}
      : method === "POST" ? { run_id: "c".repeat(32) }
      : { trip_id: TRIP, plan, mine, bookings: {} };
    return new Response(JSON.stringify(answer));
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("marking flights as booked puts the real price in the total, and can be undone", async () => {
  render(<SharedTrip id={TRIP} />);
  const panel = await screen.findByRole("region", { name: "Your bookings" });
  await userEvent.click(within(panel).getByRole("button", { name: "Mark as booked: flights" }));
  const airline = within(panel).getByLabelText("Airline") as HTMLInputElement;
  expect(airline.value).toBe("Cheap Air");
  expect(document.activeElement).toBe(airline);

  await userEvent.click(within(panel).getByRole("button", { name: "Save booking" }));
  expect(within(panel).getByRole("alert").textContent).toMatch(/in rupees/);
  expect(document.activeElement).toBe(within(panel).getByLabelText(/Total you paid/));
  await userEvent.type(within(panel).getByLabelText(/Total you paid/), "₹18,500");
  await userEvent.click(within(panel).getByRole("button", { name: "Save booking" }));

  expect(sent).toEqual([{ url: `/api/trips/${TRIP}/bookings/flight`, method: "PUT", body: { name: "Cheap Air", paid: 18500 } }]);
  expect(await within(panel).findByText(/Booked: Cheap Air, ₹18,500, ₹1,500 less than estimated/)).toBeTruthy();
  const cost = screen.getByRole("region", { name: "Cost" });
  expect(within(cost).getByText("₹22,500")).toBeTruthy();
  expect(within(cost).getAllByText("Paid")).toHaveLength(1);
  expect(document.activeElement?.textContent).toMatch(/^Edit/);

  await userEvent.click(within(panel).getByRole("button", { name: /^Edit/ }));
  await userEvent.click(within(panel).getByRole("button", { name: "Remove booking" }));
  expect(await within(cost).findByText("₹24,000")).toBeTruthy();
});

test("a booking that can't be saved keeps what was typed", async () => {
  broken = true;
  render(<SharedTrip id={TRIP} />);
  const panel = await screen.findByRole("region", { name: "Your bookings" });
  await userEvent.click(within(panel).getByRole("button", { name: "Mark as booked: hotel" }));
  const name = within(panel).getByLabelText("Hotel name") as HTMLInputElement;
  expect(name.value).toBe(""); // The made-up example isn't something to book.
  await userEvent.type(name, "Palm");
  await userEvent.type(within(panel).getByLabelText(/Total you paid/), "9000");
  await userEvent.click(within(panel).getByRole("button", { name: "Save booking" }));
  expect((await within(panel).findByRole("alert")).textContent).toMatch(/try again/);
  expect(name.value).toBe("Palm");
});

test("people a trip is shared with get booking links but no bookings", async () => {
  mine = false;
  render(<SharedTrip id={TRIP} />);
  expect(await screen.findByRole("region", { name: "A shared plan" })).toBeTruthy();
  expect(screen.queryByRole("region", { name: "Your bookings" })).toBeNull();
  const flights = screen.getByRole("link", { name: /Check fares: Cheap Air/ });
  expect(flights.getAttribute("href")).toMatch(/^https:\/\/www\.google\.com\/travel\/flights/);
  expect(flights.getAttribute("rel")).toContain("noreferrer");
  // A made-up hotel has no page to open, but the place does.
  expect(screen.queryByRole("link", { name: /Goa Grand/ })).toBeNull();
  expect(screen.getByRole("link", { name: /See all hotels/ })).toBeTruthy();
});

test("the form sends the details that were filled in, once they make sense", async () => {
  render(<AccountProvider><RequestForm /></AccountProvider>);
  await screen.findByRole("button", { name: "Plan my trip" });
  await userEvent.type(screen.getByLabelText("Describe your trip"), "Beaches in Goa");
  const back = addDays(today(), 9);
  await userEvent.type(screen.getByLabelText("Coming back"), back);
  await userEvent.click(screen.getByRole("button", { name: "Plan my trip" }));
  expect(screen.getByRole("alert").textContent).toMatch(/date you leave/);
  expect(document.activeElement).toBe(screen.getByLabelText("Leaving"));
  expect(sent).toEqual([]);

  const leave = addDays(today(), 5);
  await userEvent.type(screen.getByLabelText("Leaving"), leave);
  await userEvent.type(screen.getByLabelText("Travellers"), "2");
  await userEvent.selectOptions(screen.getByLabelText("Passport from"), "Nepal");
  await userEvent.click(screen.getByRole("button", { name: "Plan my trip" }));
  expect(sent).toEqual([{ url: "/api/runs", method: "POST", body: {
    query: "Beaches in Goa",
    details: { depart_date: leave, return_date: back, travelers: 2, passport: "Nepal" },
  } }]);
});
