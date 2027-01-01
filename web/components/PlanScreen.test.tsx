import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Run } from "@/lib/types";

import { PlanScreen } from "./PlanScreen";

const ID = "a".repeat(32);

class FakeEventSource extends EventTarget {
  static CLOSED = 2;
  static opened: FakeEventSource[] = [];
  static get last() {
    return FakeEventSource.opened.at(-1)!;
  }
  readyState = 1;
  onopen?: () => void;
  onerror?: () => void;

  constructor(readonly url: string) {
    super();
    FakeEventSource.opened.push(this);
  }
  close() {
    this.readyState = 2;
  }
  agent(id: number, event: object) {
    act(() => {
      this.dispatchEvent(
        new MessageEvent("agent", { data: JSON.stringify(event), lastEventId: String(id) }),
      );
    });
  }
  end() {
    act(() => {
      this.dispatchEvent(new MessageEvent("end", { data: "{}" }));
    });
  }
}

let run: Run;
let posts: { url: string; body: unknown }[];
let respond: (url: string) => { status: number; body?: unknown };

beforeEach(() => {
  FakeEventSource.opened = [];
  posts = [];
  respond = () => ({ status: 200 });
  run = {
    run_id: ID,
    query: "Goa please",
    status: "awaiting_review",
    error: "",
    revisions_left: 5,
    plan: {
      extracted_requirements: { destination: "Goa", days: 3, budget: 20000 },
      budget_report: { user_budget: 20000, estimated_trip_cost: 25000 },
    },
  };
  vi.stubGlobal("EventSource", FakeEventSource);
  vi.stubGlobal("fetch", async (url: string, init?: RequestInit) => {
    if (init?.method === "POST") posts.push({ url, body: JSON.parse(String(init.body)) });
    const { status, body = run } = respond(url);
    return new Response(JSON.stringify(body), { status });
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("the plan fills in while the agents work, then can be reviewed", async () => {
  run = { ...run, status: "running", plan: {} };
  render(<PlanScreen id={ID} />);
  await screen.findByText("Goa please");
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  expect(FakeEventSource.last.url).toBe(`/api/runs/${ID}/stream?after=0`);

  FakeEventSource.last.agent(1, {
    agent: "planner_agent",
    status: "completed",
    data: { extracted_requirements: { destination: "Goa", days: 3 } },
  });
  expect(screen.getByRole("heading", { level: 1, name: "3 days in Goa" })).toBeTruthy();
  FakeEventSource.last.agent(2, {
    agent: "hotel_agent",
    status: "completed",
    data: { hotel_options: [{ hotel_name: "Sea View", location: "", price_per_night: 0, rating: 0 }] },
  });
  const hotels = screen.getByRole("region", { name: "Hotels" });
  expect(within(hotels).getByText("Price not found")).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Approve plan" })).toBeNull();

  run = { ...run, status: "awaiting_review" };
  FakeEventSource.last.end();
  expect(await screen.findByRole("button", { name: "Approve plan" })).toBeTruthy();
  expect(FakeEventSource.last.readyState).toBe(FakeEventSource.CLOSED);
});

test("asking for changes follows the agents from the last event seen", async () => {
  run = { ...run, status: "running" };
  render(<PlanScreen id={ID} />);
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  FakeEventSource.last.agent(7, { agent: "critic_agent", status: "completed" });
  run = { ...run, status: "awaiting_review" };
  FakeEventSource.last.end();

  const user = userEvent.setup();
  await user.click(await screen.findByRole("button", { name: "Ask for changes" }));
  await user.click(screen.getByRole("button", { name: "Update plan" }));
  expect(screen.getByRole("alert").textContent).toBe("Say what you’d like to change.");
  expect(posts).toEqual([]);

  await user.type(screen.getByLabelText("What should change?"), "make it 2 days");
  await user.click(screen.getByRole("button", { name: "Update plan" }));
  expect(posts).toEqual([
    { url: `/api/runs/${ID}/decision`, body: { decision: "revise", comments: "make it 2 days" } },
  ]);
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(2));
  expect(FakeEventSource.last.url).toBe(`/api/runs/${ID}/stream?after=7`);
  // The button that had focus is gone; focus moves to the progress.
  expect(document.activeElement?.id).toBe("progress");
  expect(document.activeElement?.textContent).toBe("Updating your plan");
});

test("approving", async () => {
  render(<PlanScreen id={ID} />);
  const button = await screen.findByRole("button", { name: "Approve plan" });
  expect(screen.getByText("₹5,000 over your ₹20,000 budget")).toBeTruthy();
  run = { ...run, status: "approved" };
  await userEvent.click(button);
  const done = await screen.findByRole("heading", { name: "Plan approved" });
  await waitFor(() => expect(document.activeElement).toBe(done));
});

test("a plan reviewed in another tab shows where it stands", async () => {
  render(<PlanScreen id={ID} />);
  const button = await screen.findByRole("button", { name: "Approve plan" });
  run = { ...run, status: "approved" };
  respond = (url) => ({ status: url.endsWith("/decision") ? 409 : 200 });
  await userEvent.click(button);
  expect(await screen.findByRole("heading", { name: "Plan approved" })).toBeTruthy();
});

test("a failed approval can be repeated", async () => {
  render(<PlanScreen id={ID} />);
  const button = await screen.findByRole("button", { name: "Approve plan" });
  respond = () => ({ status: 500 });
  await userEvent.click(button);
  expect((await screen.findByRole("alert")).textContent).toMatch(/try again/);
  expect(screen.getByRole("button", { name: "Approve plan" })).toBeTruthy();
});

test("a failed run can be retried", async () => {
  run = { ...run, status: "failed", error: "The AI service is busy." };
  render(<PlanScreen id={ID} />);
  expect(await screen.findByText("The AI service is busy.")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Try again" }));
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  expect(posts[0].url).toBe(`/api/runs/${ID}/retry`);
});

test("a refused stream is opened again", async () => {
  run = { ...run, status: "running" };
  render(<PlanScreen id={ID} />);
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  vi.useFakeTimers();
  FakeEventSource.last.close();
  act(() => FakeEventSource.last.onerror?.());
  expect(screen.getByText(/Reconnecting/)).toBeTruthy();
  act(() => vi.advanceTimersByTime(3000));
  expect(FakeEventSource.opened).toHaveLength(2);
  act(() => FakeEventSource.last.onopen?.());
  expect(screen.queryByText(/Reconnecting/)).toBeNull();
});

test("unknown plans and lost connections are told apart", async () => {
  respond = () => ({ status: 404 });
  render(<PlanScreen id={ID} />);
  expect(await screen.findByText("We can’t find this plan")).toBeTruthy();
  cleanup();

  respond = () => ({ status: 500 });
  render(<PlanScreen id={ID} />);
  const again = await screen.findByRole("button", { name: "Try again" });
  respond = () => ({ status: 200 });
  await userEvent.click(again);
  expect(await screen.findByRole("heading", { level: 1, name: "3 days in Goa" })).toBeTruthy();
});

test("someone signed out is asked to sign in, not told the plan is gone", async () => {
  respond = () => ({ status: 401 });
  render(<PlanScreen id={ID} />);
  expect(await screen.findByRole("heading", { name: "Sign in to see this plan" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Sign in with Google" }).getAttribute("href")).toBe(
    `/api/auth/login?next=%2Fplan%2F${ID}`,
  );
});

test("a change past today's limit says when more are allowed", async () => {
  respond = (url) =>
    url.endsWith("/decision")
      ? { status: 429, body: { limit: "changes", resets_at: "2026-12-27T00:00:00+00:00" } }
      : { status: 200 };
  render(<PlanScreen id={ID} />);
  await userEvent.click(await screen.findByRole("button", { name: "Ask for changes" }));
  await userEvent.type(screen.getByLabelText("What should change?"), "cheaper hotel");
  await userEvent.click(screen.getByRole("button", { name: "Update plan" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/You’ve used all of today’s changes/);
});

test("a station opens its agent's details, and closing goes back to it", async () => {
  run = { ...run, status: "running", plan: {} };
  render(<PlanScreen id={ID} />);
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  FakeEventSource.last.agent(1, { agent: "weather_agent", status: "started", at: 100 });
  FakeEventSource.last.agent(2, {
    agent: "weather_agent",
    status: "completed",
    at: 101.4,
    source: "OpenWeather",
    data: { weather_report: { temperature: "29°C", condition: "clear sky" } },
  });

  const station = screen.getByRole("button", { name: /^Weather/ });
  await userEvent.click(station);
  const details = screen.getByRole("region", { name: "Weather agent" });
  expect(document.activeElement?.textContent).toBe("Weather agent");
  for (const text of ["29°C, clear sky", "OpenWeather", "1.4 seconds"]) {
    expect(within(details).getByText(text)).toBeTruthy();
  }

  await userEvent.keyboard("{Escape}");
  expect(screen.queryByRole("region", { name: "Weather agent" })).toBeNull();
  expect(document.activeElement).toBe(station);
});

test("prices say where they came from and which ones are in the total", async () => {
  run.plan = {
    extracted_requirements: { destination: "Goa", origin: "Delhi", days: 3, travelers: 2 },
    budget_report: { estimated_trip_cost: 24000, flight_cost: 20000, hotel_cost: 4000 },
    flight_source: "LLM",
    flight_options: [
      { airline: "Costly Air", departure: "06:00", arrival: "Goa Mopa", estimated_price: 9000 },
      { airline: "Cheap Air", departure: "Unknown", arrival: "09:00", estimated_price: 5000 },
    ],
    hotel_source: "Dummy",
    hotel_options: [{ hotel_name: "Goa Grand", location: "Goa", price_per_night: 2000, rating: 4.5 }],
  };
  render(<PlanScreen id={ID} />);
  const flights = await screen.findByRole("region", { name: "Flights" });
  expect(within(flights).getByText(/general knowledge, not a search/)).toBeTruthy();
  const [costly, cheap] = within(flights).getAllByRole("listitem");
  expect(within(costly).getByText("Goa Mopa")).toBeTruthy();
  expect(within(costly).queryByText("Used in your total")).toBeNull();
  expect(within(cheap).getByText("Used in your total")).toBeTruthy();

  const hotels = screen.getByRole("region", { name: "Hotels" });
  expect(within(hotels).getByText(/made-up example/)).toBeTruthy();
  expect(within(hotels).getByText("₹4,000 for 2 nights")).toBeTruthy();
});

test("a hotel price or rating the AI guessed is marked", async () => {
  run.plan = {
    hotel_source: "Tavily + LLM",
    hotel_options: [
      { hotel_name: "Found", location: "Goa", price_per_night: 2000, rating: 4.5 },
      { hotel_name: "Guessed", location: "Goa", price_per_night: 3000, price_estimated: true, rating: 4, rating_estimated: true },
    ],
  };
  render(<PlanScreen id={ID} />);
  const hotels = await screen.findByRole("region", { name: "Hotels" });
  const [found, guessed] = within(hotels).getAllByRole("listitem");
  expect(within(found).queryByText("AI estimate")).toBeNull();
  expect(within(guessed).getAllByText("AI estimate")).toHaveLength(2);
  expect(within(hotels).getByText(/the pages we found didn’t give/)).toBeTruthy();
});

test("a fare the AI guessed is marked", async () => {
  run.plan = {
    flight_source: "Tavily + LLM",
    flight_options: [
      { airline: "Found Air", departure: "06:00", arrival: "09:00", estimated_price: 9000, round_trip: true },
      { airline: "Guessed Air", departure: "06:00", arrival: "09:00", estimated_price: 9500, round_trip: true, price_estimated: true },
    ],
  };
  render(<PlanScreen id={ID} />);
  const flights = await screen.findByRole("region", { name: "Flights" });
  const [found, guessed] = within(flights).getAllByRole("listitem");
  expect(within(found).queryByText("AI estimate")).toBeNull();
  expect(within(guessed).getByText("AI estimate")).toBeTruthy();
  expect(within(flights).getByText(/fares the pages we found didn’t give/)).toBeTruthy();
});

test.each([
  [{ kind: "forecast" as const }, "Weather forecast", /^For Denpasar, 10 Mar 2027 to 14 Mar 2027\. Forecasts change/],
  [{ kind: "usual" as const, years: 4 }, "Usual weather", /^What Denpasar was like around 10 Mar to 14 Mar in the last 4 years/],
  [{ kind: "estimate" as const }, "Usual weather", /^An AI estimate for Denpasar/],
  [{}, "Weather today", /^This is today’s weather/],
])("the weather says which days it is for: %o", async (weather, label, note) => {
  run.plan = {
    weather_report: {
      temperature: "24 to 31°C", condition: "dry", place: "Denpasar",
      start: "2027-03-10", end: "2027-03-14", ...weather,
    },
  };
  render(<PlanScreen id={ID} />);
  const part = await screen.findByRole("region", { name: "Before you go" });
  expect(within(part).getByText(label)).toBeTruthy();
  expect(within(part).getByText("24 to 31°C, Dry")).toBeTruthy();
  expect(within(part).getByText(note)).toBeTruthy();
});

test("a finished plan can be watched being made, change by change", async () => {
  vi.stubGlobal("matchMedia", () => ({ matches: true })); // Reduced motion: starts at the end.
  render(<PlanScreen id={ID} />);
  await userEvent.click(await screen.findByRole("button", { name: "See how this plan was made" }));
  expect(FakeEventSource.last.url).toBe(`/api/runs/${ID}/stream?after=0`);
  FakeEventSource.last.agent(1, { agent: "planner_agent", status: "started", at: 10 });
  FakeEventSource.last.agent(2, { agent: "planner_agent", status: "completed", at: 12 });
  FakeEventSource.last.agent(3, { agent: "revision_agent", status: "started", at: 50 });
  FakeEventSource.last.agent(4, {
    agent: "revision_agent", status: "completed", at: 53,
    data: { revision_history: [{ comments: "make it 2 days" }] },
  });
  FakeEventSource.last.end();

  const story = screen.getByRole("region", { name: "How this plan was made" });
  expect(await within(story).findByText(/1 agent worked on this, taking 2.0 seconds/)).toBeTruthy();
  await userEvent.click(within(story).getByRole("button", { name: "Change 1" }));
  expect(within(story).getByText("make it 2 days")).toBeTruthy();
  await userEvent.click(within(story).getByRole("button", { name: "Play again" }));
  expect(within(story).getByRole("button", { name: "Pause" })).toBeTruthy();

  await userEvent.click(within(story).getByRole("button", { name: "Close" }));
  expect(within(story).queryByRole("slider")).toBeNull();
});

test("a replay that can't be loaded can be tried again", async () => {
  render(<PlanScreen id={ID} />);
  await userEvent.click(await screen.findByRole("button", { name: "See how this plan was made" }));
  act(() => FakeEventSource.last.onerror?.());
  await userEvent.click(await screen.findByRole("button", { name: "Try again" }));
  expect(FakeEventSource.opened).toHaveLength(2);
  FakeEventSource.last.end();
  expect(await screen.findByText(/didn’t keep a record/)).toBeTruthy();
});

test("says how many plans are ahead until this one starts", async () => {
  run = { ...run, status: "running", plan: {} };
  render(<PlanScreen id={ID} />);
  await waitFor(() => expect(FakeEventSource.opened).toHaveLength(1));
  const queue = (ahead: number | null) =>
    act(() => void FakeEventSource.last.dispatchEvent(new MessageEvent("queue", { data: JSON.stringify({ ahead }) })));
  queue(2);
  expect(screen.getByText(/2 plans to start before yours/)).toBeTruthy();
  queue(0);
  expect(screen.getByText(/Yours is next/)).toBeTruthy();
  queue(null);
  expect(screen.queryByText(/Waiting in line/)).toBeNull();
});
