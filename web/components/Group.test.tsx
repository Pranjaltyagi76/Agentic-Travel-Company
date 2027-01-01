import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AccountProvider } from "@/lib/account";
import type { Expense, Group, Plan } from "@/lib/types";

import { SharedTrip } from "./SharedTrip";

vi.mock("./TripMap", () => ({ TripMap: () => null }));

const TRIP = "b".repeat(32);
const plan: Plan = {
  extracted_requirements: { destination: "Goa", days: 3, travelers: 2 },
  flight_source: "Tavily + LLM",
  flight_options: [
    { airline: "Cheap Air", departure: "", arrival: "", estimated_price: 5000 },
    { airline: "Nice Air", departure: "", arrival: "", estimated_price: 14000 },
  ],
  hotel_source: "Dummy",
  hotel_options: [{ hotel_name: "Made Up", location: "", price_per_night: 1, rating: 0 }],
};
const party = (changes: Partial<Group> = {}): Group => ({
  me: "asha",
  members: [
    { id: "asha", name: "Asha", owner: true, gone: false },
    { id: "ravi", name: "Ravi", owner: false, gone: false },
  ],
  votes: [{ member: "ravi", kind: "flight", option: 1 }],
  expenses: [],
  invite: "c0de",
  ...changes,
});
const taxi: Expense = { id: "taxi", kind: "expense", title: "Taxi", amount: 901, paid_by: "ravi", split_between: ["asha", "ravi"], added_by: "ravi" };

let sent: { url: string; method: string; body: unknown }[];
let mine: boolean;
let group: Group | null;
let signedIn: boolean;
/** What the server says to a change: the new group, or an error. */
let answer: { status?: number; group?: Group | null };

beforeEach(() => {
  sent = [];
  mine = true;
  group = party();
  signedIn = true;
  answer = { group: party() };
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    if (method !== "GET") {
      sent.push({ url: url.replace(`/api/trips/${TRIP}`, ""), method, body: init.body && JSON.parse(String(init.body)) });
      return new Response(JSON.stringify({ group: answer.group }), { status: answer.status ?? 200 });
    }
    return new Response(JSON.stringify(url === "/api/me"
      ? { signin_available: true, trips_per_day: 3, limits: null, user: signedIn ? { name: "Asha Rao", email: "a@example.com" } : null }
      : { trip_id: TRIP, plan, mine, bookings: {}, group }));
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const open = (invite?: string) => render(<AccountProvider><SharedTrip id={TRIP} invite={invite} /></AccountProvider>);
const part = (name: string) => screen.findByRole("region", { name });

test("the owner starts a group and shares its invite link", async () => {
  group = null;
  const user = userEvent.setup(); // Brings a clipboard.
  open();
  const together = await part("Going together");
  expect(screen.queryByRole("region", { name: "Shared costs" })).toBeNull();
  const name = within(together).getByLabelText(/Your name/) as HTMLInputElement;
  await waitFor(() => expect(name.value).toBe("Asha"));
  await user.click(within(together).getByRole("button", { name: "Create invite link" }));
  expect(sent).toEqual([{ url: "/invite", method: "POST", body: { name: "Asha" } }]);

  await user.click(await within(together).findByRole("button", { name: "Share invite link" }));
  expect(await within(together).findByText("Invite link copied.")).toBeTruthy();
  expect(await navigator.clipboard.readText()).toBe(`${location.origin}/trip/${TRIP}?join=c0de`);
});

test("an invite asks for a name, joins, and leaves the address", async () => {
  mine = false;
  group = null;
  answer = { group: party({ me: "ravi" }) };
  window.history.replaceState(null, "", `/trip/${TRIP}?join=c0de`);
  open("c0de");
  const invite = await part("You’re invited on this trip");
  const name = await within(invite).findByLabelText(/Your name/);
  await userEvent.clear(name);
  await userEvent.click(within(invite).getByRole("button", { name: "Join the trip" }));
  expect(within(invite).getByRole("alert").textContent).toBe("Enter a name.");
  await userEvent.type(name, "Ravi{Enter}");
  expect(sent).toEqual([{ url: "/members", method: "POST", body: { code: "c0de", name: "Ravi" } }]);
  const together = await part("Going together");
  expect(within(together).getByText("2 people are going.", { exact: false })).toBeTruthy();
  expect(within(together).queryByRole("button", { name: /invite|Remove/ })).toBeNull();
  expect(screen.queryByText("You’re invited on this trip")).toBeNull();
  expect(screen.queryByRole("region", { name: "Your bookings" })).toBeNull();
  expect(location.search).toBe("");
});

test("an invite needs a sign-in, and comes back to itself", async () => {
  mine = signedIn = false;
  group = null;
  open("c0de");
  expect((await screen.findByRole("link", { name: "Sign in with Google to join" })).getAttribute("href"))
    .toBe(`/api/auth/login?next=${encodeURIComponent(`/trip/${TRIP}?join=c0de`)}`);
});

test("an old invite says so", async () => {
  mine = false;
  group = null;
  answer = { status: 404 };
  open("old");
  await userEvent.click(await screen.findByRole("button", { name: "Join the trip" }));
  expect((await screen.findByRole("alert")).textContent).toBe("This invite no longer works. Ask for a new link.");
});

test("without an invite, a shared trip shows nothing of the group", async () => {
  mine = false;
  group = null;
  open();
  await part("Flights");
  expect(screen.queryByText("Going together")).toBeNull();
  expect(screen.queryByRole("button", { name: /Vote/ })).toBeNull();
});

test("votes show who wants what, and can be taken back", async () => {
  answer = { group: party({ votes: [...party().votes, { member: "asha", kind: "flight", option: 1 }] }) };
  open();
  const nice = within(await part("Flights")).getAllByRole("listitem")[1];
  expect(nice.textContent).toContain("1: Ravi");
  await userEvent.click(within(nice).getByRole("button", { name: "Vote for this: Nice Air" }));
  expect(sent).toEqual([{ url: "/votes/flight", method: "PUT", body: { option: 1 } }]);
  await userEvent.click(await within(nice).findByRole("button", { name: "Take back vote: Nice Air" }));
  expect(nice.textContent).toContain("2: You, Ravi");
  expect(sent[1].body).toEqual({ option: null });
  // Made-up examples aren't worth voting on.
  expect(within(await part("Hotels")).queryByRole("button")).toBeNull();
});

test("a cost is checked, then split between the people chosen", async () => {
  answer = { group: party({ expenses: [taxi] }) };
  open();
  const costs = await part("Shared costs");
  await userEvent.click(within(costs).getByRole("button", { name: "Add a cost" }));
  const form = within(costs).getByRole("form", { name: "Add a cost" });
  const save = () => userEvent.click(within(form).getByRole("button", { name: "Save cost" }));
  await save();
  expect(within(form).getByRole("alert").textContent).toBe("Say what it was for.");
  await userEvent.type(within(form).getByLabelText("What was it for?"), "Lunch");
  await save();
  expect(document.activeElement).toBe(within(form).getByLabelText("Amount, in ₹"));
  await userEvent.type(within(form).getByLabelText("Amount, in ₹"), "1,200");
  await userEvent.click(within(form).getByLabelText("Asha"));
  await userEvent.click(within(form).getByLabelText("Ravi"));
  await save();
  expect(within(form).getByRole("alert").textContent).toMatch(/at least one person/);
  expect(sent).toEqual([]);
  await userEvent.click(within(form).getByLabelText("Ravi"));
  await save();
  expect(sent[0]).toEqual({ url: "/expenses", method: "POST", body: {
    kind: "expense", title: "Lunch", amount: 1200, paid_by: "asha", split_between: ["ravi"],
  } });
  expect(await within(costs).findByText("You pay Ravi ₹451")).toBeTruthy();
});

test("paying back is noted as a payment", async () => {
  group = party({ expenses: [taxi] });
  answer = { group: party({ expenses: [taxi, { ...taxi, id: "back", kind: "payment", title: "", amount: 451, paid_by: "asha", split_between: ["ravi"] }] }) };
  open();
  const costs = await part("Shared costs");
  await userEvent.click(within(costs).getByRole("button", { name: /^Mark as paid/ }));
  expect(sent[0].body).toEqual({ kind: "payment", amount: 451, paid_by: "asha", split_between: ["ravi"] });
  expect(await within(costs).findByText("₹901 spent together. Everyone is even.")).toBe(document.activeElement);
  expect(within(costs).getByText("You paid Ravi back")).toBeTruthy();
});

test("removing someone asks first", async () => {
  answer = { group: party({ members: [party().members[0]] }) };
  open();
  const together = await part("Going together");
  await userEvent.click(within(together).getByRole("button", { name: "Remove: Ravi" }));
  await userEvent.click(within(together).getByRole("button", { name: "Cancel" }));
  expect(document.activeElement).toBe(within(together).getByRole("button", { name: "Remove: Ravi" }));
  await userEvent.click(within(together).getByRole("button", { name: "Remove: Ravi" }));
  await userEvent.click(within(together).getByRole("button", { name: "Remove" }));
  expect(sent).toEqual([{ url: "/members/ravi", method: "DELETE", body: undefined }]);
  expect(await within(together).findByText(/No one has joined yet/)).toBeTruthy();
});

test("a member can leave, and only deletes the costs they added", async () => {
  mine = false;
  group = party({ me: "ravi", invite: undefined, expenses: [taxi, { ...taxi, id: "tea", title: "Tea", added_by: "asha" }] });
  answer = { group: null };
  open();
  const costs = await part("Shared costs");
  expect(within(costs).getAllByRole("button", { name: /^Delete/ }).map((b) => b.textContent)).toEqual(["Delete: Taxi"]);
  await userEvent.click(screen.getByRole("button", { name: "Leave group" }));
  await userEvent.click(screen.getByRole("button", { name: "Leave" }));
  await waitFor(() => expect(screen.queryByText("Going together")).toBeNull());
  expect(sent).toEqual([{ url: "/members/ravi", method: "DELETE", body: undefined }]);
});

test("coming back to the tab shows what others did", async () => {
  open();
  await part("Shared costs");
  group = party({ expenses: [taxi] });
  document.dispatchEvent(new Event("visibilitychange"));
  expect(await screen.findByText("You pay Ravi ₹451")).toBeTruthy();
});
