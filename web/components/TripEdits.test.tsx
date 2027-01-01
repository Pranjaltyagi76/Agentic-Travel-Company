import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { directionsUrl } from "@/lib/booking";
import { flightInTotal } from "@/lib/costs";
import { suggestPacking } from "@/lib/packing";
import type { Plan } from "@/lib/types";

import { SharedTrip } from "./SharedTrip";

vi.mock("./TripMap", () => ({ TripMap: () => null }));

const TRIP = "b".repeat(32);
const plan: Plan = {
  extracted_requirements: { destination: "Goa", depart_date: "2027-03-10", days: 3, travelers: 2 },
  budget_report: { estimated_trip_cost: 24000, flight_cost: 20000, hotel_cost: 4000 },
  flight_source: "Tavily + LLM",
  flight_options: [
    { airline: "Cheap Air", departure: "", arrival: "", estimated_price: 5000 },
    { airline: "Nice Air", departure: "", arrival: "", estimated_price: 14000, round_trip: true },
    { airline: "No Price Air", departure: "", arrival: "", estimated_price: 0 },
  ],
  itinerary: [
    { day: 1, breakfast: "Poha", morning_activity: "Beach", places: ["Baga Beach"] },
    { day: 2, lunch: "Thali", places: ["Fort Aguada", "Old Goa"] },
  ],
};
let sent: { url: string; body: unknown }[];
let extra: { mine: boolean; bookings: object; packing: unknown };
let broken: boolean;

beforeEach(() => {
  sent = [];
  extra = { mine: true, bookings: {}, packing: null };
  broken = false;
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    if (init.method !== "PUT") return new Response(JSON.stringify({ trip_id: TRIP, plan, ...extra }));
    const body = JSON.parse(String(init.body));
    sent.push({ url, body });
    if (broken) return new Response("{}", { status: 500 });
    return new Response(JSON.stringify(
      url.endsWith("/packing") ? { packing: body.items }
        : url.endsWith("/choice") ? { plan: { ...plan, edited: true, chosen: { flight: body.option },
          budget_report: { ...plan.budget_report, flight_cost: 28000, estimated_trip_cost: 32000 } } }
          : { plan: { ...plan, edited: true, itinerary: [{ day: 1, ...body }, plan.itinerary![1]] } },
    ));
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

test("a day can be rewritten, and emptied parts go", async () => {
  render(<SharedTrip id={TRIP} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit day 1" }));
  const form = screen.getByRole("form", { name: "Edit day 1" });
  const breakfast = within(form).getByLabelText("Breakfast");
  expect(document.activeElement).toBe(breakfast);
  await userEvent.clear(breakfast);
  await userEvent.clear(within(form).getByLabelText("Morning"));
  await userEvent.click(within(form).getByRole("button", { name: "Save day" }));
  expect(within(form).getByRole("alert").textContent).toMatch(/at least one part/);
  expect(sent).toEqual([]);

  await userEvent.type(within(form).getByLabelText("Morning"), "Spice farm");
  await userEvent.type(within(form).getByLabelText("Places on the map"), "{Enter}Sahakari Farm{Enter}");
  await userEvent.click(within(form).getByRole("button", { name: "Save day" }));
  expect(sent).toEqual([{ url: `/api/trips/${TRIP}/days/1`, body: {
    breakfast: "", morning_activity: "Spice farm", lunch: "", afternoon_activity: "", dinner: "",
    places: ["Baga Beach", "Sahakari Farm"],
  } }]);
  expect(await screen.findByText("Spice farm")).toBeTruthy();
  expect(screen.queryByText("Poha")).toBeNull();
  expect(document.activeElement).toBe(screen.getByRole("button", { name: "Edit day 1" }));
});

test("a day that can't be saved keeps what was typed", async () => {
  broken = true;
  render(<SharedTrip id={TRIP} />);
  await userEvent.click(await screen.findByRole("button", { name: "Edit day 2" }));
  await userEvent.type(screen.getByLabelText("Dinner"), "Fish curry");
  await userEvent.click(screen.getByRole("button", { name: "Save day" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/try again/);
  expect((screen.getByLabelText("Dinner") as HTMLTextAreaElement).value).toBe("Fish curry");
});

test("picking another flight changes the total", async () => {
  render(<SharedTrip id={TRIP} />);
  const flights = await screen.findByRole("region", { name: "Flights" });
  expect(within(flights).getAllByRole("button")).toHaveLength(1); // Not the one in use, nor the one with no price.
  await userEvent.click(within(flights).getByRole("button", { name: "Use in my total: Nice Air" }));
  expect(sent).toEqual([{ url: `/api/trips/${TRIP}/choice`, body: { kind: "flight", option: 1 } }]);
  const [cheap, nice] = within(flights).getAllByRole("listitem");
  expect(await within(nice).findByText("Used in your total")).toBe(document.activeElement);
  expect(within(cheap).getByRole("button")).toBeTruthy();
  expect(within(screen.getByRole("region", { name: "Cost" })).getByText("₹32,000")).toBeTruthy();
});

test("a booked flight is settled, so no other can be picked", async () => {
  extra.bookings = { flight: { name: "Cheap Air", paid: 18500 } };
  render(<SharedTrip id={TRIP} />);
  const flights = await screen.findByRole("region", { name: "Flights" });
  expect(within(flights).queryByRole("button")).toBeNull();
});

test("made-up sample fares can't be picked", async () => {
  const real = plan.flight_source;
  plan.flight_source = "Dummy";
  render(<SharedTrip id={TRIP} />);
  const flights = await screen.findByRole("region", { name: "Flights" });
  plan.flight_source = real;
  expect(within(flights).queryByRole("button")).toBeNull();
});

test("of two options at the same price, the one picked is marked", () => {
  const same = { ...plan, flight_options: [plan.flight_options![0], { ...plan.flight_options![0], airline: "Twin" }] };
  expect(flightInTotal(same)).toBe(0);
  expect(flightInTotal({ ...same, chosen: { flight: 1 } })).toBe(1);
});

test("the packing list starts from the plan, and each change is saved", async () => {
  render(<SharedTrip id={TRIP} />);
  const list = await screen.findByRole("region", { name: "Packing list" });
  const total = within(list).getAllByRole("checkbox").length;
  await userEvent.click(within(list).getByRole("checkbox", { name: /^Cards/ }));
  expect(within(list).getByText(`1 of ${total} packed`)).toBeTruthy();
  await userEvent.type(within(list).getByLabelText("Add something"), "Book{Enter}");
  await userEvent.click(within(list).getByRole("button", { name: "Remove Medicines and plasters" }));
  await waitFor(() => {
    const last = sent.at(-1)!.body as { items: { name: string; packed: boolean }[] };
    expect(last.items).toContainEqual({ name: "Book", packed: false });
    expect(last.items).toContainEqual({ name: "Cards and some cash", packed: true });
    expect(last.items.some(({ name }) => name.startsWith("Medicines"))).toBe(false);
  });
});

test("people a trip is shared with can't change it or see the packing list", async () => {
  extra = { ...extra, mine: false };
  render(<SharedTrip id={TRIP} />);
  expect(await screen.findByText("Poha")).toBeTruthy();
  expect(screen.queryByRole("button", { name: /Edit day|Use in my total/ })).toBeNull();
  expect(screen.queryByRole("region", { name: "Packing list" })).toBeNull();
  expect(screen.getByRole("link", { name: "Add to calendar" }).getAttribute("href")).toBe(`/api/trips/${TRIP}/calendar`);
  expect(screen.getByRole("link", { name: /Directions: day 2/ })).toBeTruthy();
});

test("directions go through a day's places in order", () => {
  const route = new URL(directionsUrl(["Tanah Lot", "Ubud", "Ubud", "Seminyak Beach, Bali"], "Bali")!);
  expect(Object.fromEntries(route.searchParams)).toEqual({
    api: "1", origin: "Tanah Lot, Bali", waypoints: "Ubud, Bali", destination: "Seminyak Beach, Bali",
  });
  expect(new URL(directionsUrl(["Ubud"], "Bali")!).searchParams.has("origin")).toBe(false);
  expect(directionsUrl([], "Bali")).toBeUndefined();
});

test("what to pack follows the weather, the visa and the days", () => {
  const names = (changes: Plan) => suggestPacking({ ...plan, ...changes }).map(({ name }) => name).join("\n");
  const beach = names({ weather_report: { temperature: "24 to 31°C", condition: "rain on most days" } });
  for (const item of ["Swimwear", "Sunscreen", "Rain jacket", "Photo ID", "3 days"]) expect(beach).toContain(item);
  expect(beach).not.toMatch(/Warm|Visa papers|Gloves/);
  const cold = names({
    itinerary: [], weather_report: { temperature: "-16 to -6°C", condition: "snow on 1 of 5 days" },
    visa_report: { visa_required: true, visa_type: "e-Visa" },
  });
  for (const item of ["Gloves", "Waterproof shoes", "Passport", "Visa papers (e-Visa)"]) expect(cold).toContain(item);
  expect(cold).not.toMatch(/Swimwear|Sunscreen/);
  // No weather, no guesses about it.
  expect(names({})).not.toMatch(/Sunscreen|Warm|Rain/);
});
