import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AccountProvider } from "@/lib/account";
import type { MapData } from "@/lib/types";

import { Offers } from "./PlanParts";
import { SavedTrips } from "./SavedTrips";
import { TripActions } from "./TripActions";
import { TripMap } from "./TripMap";

vi.mock("./MapView", () => ({
  default: ({ data }: { data: MapData }) => (
    <p>Map with {data.days.flatMap((day) => day.places).length} places</p>
  ),
}));

const RUN = "a".repeat(32);
const TRIP = "b".repeat(32);

type Reply = { status?: number; body?: unknown };
let calls: { url: string; method: string }[];
let reply: (url: string, method: string) => Reply;

beforeEach(() => {
  calls = [];
  reply = () => ({ body: {} });
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    calls.push({ url, method });
    const { status = 200, body = {} } = reply(url, method);
    return new Response(status === 204 ? null : JSON.stringify(body), { status });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

test("saving an approved plan adds it to your trips", async () => {
  reply = () => ({ status: 201, body: { trip_id: TRIP } });
  render(<TripActions plan={{}} runId={RUN} title="3 days in Goa" />);
  expect(screen.getByRole("link", { name: "Download PDF" }).getAttribute("href")).toBe(
    `/api/runs/${RUN}/pdf`,
  );

  await userEvent.click(screen.getByRole("button", { name: "Save to your trips" }));
  expect(await screen.findByText(/Saved to/)).toBeTruthy();
  expect(screen.queryByRole("button", { name: "Save to your trips" })).toBeNull();
  expect(document.activeElement?.textContent).toBe("Share a link");
  expect(screen.getByRole("link", { name: "Download PDF" }).getAttribute("href")).toBe(
    `/api/trips/${TRIP}/pdf`,
  );

  expect(calls).toEqual([{ url: "/api/trips", method: "POST" }]);

  // Coming back to the plan later: already saved.
  cleanup();
  render(<TripActions plan={{}} runId={RUN} savedTripId={TRIP} title="3 days in Goa" />);
  expect(screen.queryByRole("button", { name: "Save to your trips" })).toBeNull();
  expect(screen.getByText(/Saved to/)).toBeTruthy();
});

test("sharing saves the plan, then copies a read-only link", async () => {
  reply = () => ({ status: 201, body: { trip_id: TRIP } });
  const user = userEvent.setup();
  const copy = vi.spyOn(navigator.clipboard, "writeText");
  render(<TripActions plan={{}} runId={RUN} title="3 days in Goa" />);
  await user.click(screen.getByRole("button", { name: "Share a link" }));
  expect(await screen.findByText(/Link copied/)).toBeTruthy();
  expect(copy).toHaveBeenCalledWith(`${location.origin}/trip/${TRIP}`);
});

test("the share sheet is used where there is one", async () => {
  const share = vi.fn().mockResolvedValue(undefined);
  vi.stubGlobal("navigator", { ...navigator, share });
  render(<TripActions plan={{}} tripId={TRIP} title="3 days in Goa" />);
  expect(screen.queryByRole("button", { name: "Save to your trips" })).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Share a link" }));
  expect(share).toHaveBeenCalledWith({
    title: "3 days in Goa",
    url: `${location.origin}/trip/${TRIP}`,
  });
  expect(calls).toEqual([]);
});

test("a failed save says so and can be repeated", async () => {
  reply = () => ({ status: 500 });
  render(<TripActions plan={{}} runId={RUN} title="Goa" />);
  await userEvent.click(screen.getByRole("button", { name: "Save to your trips" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/try again/);
  expect(screen.getByRole("button", { name: "Save to your trips" })).toBeTruthy();
});

const SIGNED_IN = {
  signin_available: true,
  trips_per_day: 3,
  user: { name: "Asha", email: "asha@example.com" },
  limits: { trips_left: 3, changes_left: 10, trips_per_day: 3, changes_per_day: 10,
            paused: false, resets_at: "2026-12-27T00:00:00+00:00" },
};

test("saved trips are listed and deleted after a second click", async () => {
  reply = (url, method) =>
    url === "/api/me"
      ? { body: SIGNED_IN }
      : method === "DELETE"
      ? { status: 204 }
      : {
          body: [
            { trip_id: TRIP, destination: "Goa", created_at: "2026-12-26T10:00:00" },
            { trip_id: "d".repeat(32), destination: "Udaipur", created_at: "bad" },
          ],
        };
  const user = userEvent.setup();
  render(
    <AccountProvider>
      <SavedTrips />
    </AccountProvider>,
  );
  const goa = await screen.findByRole("link", { name: "Goa" });
  expect(goa.getAttribute("href")).toBe(`/trip/${TRIP}`);
  expect(screen.getByText("Saved 26 Dec 2026")).toBeTruthy();

  await user.click(screen.getByRole("button", { name: "Delete Goa" }));
  expect(calls.filter((c) => c.method === "DELETE")).toEqual([]);
  await user.click(screen.getByRole("button", { name: "Delete" }));
  await waitFor(() => expect(screen.queryByRole("link", { name: "Goa" })).toBeNull());
  expect(calls.at(-1)).toEqual({ url: `/api/trips/${TRIP}`, method: "DELETE" });
  expect(document.activeElement?.textContent).toBe("Your saved trips");
});

test("someone signed out sees no list and asks for none", async () => {
  reply = () => ({ body: { ...SIGNED_IN, user: null, limits: null } });
  const { container } = render(
    <AccountProvider>
      <SavedTrips />
    </AccountProvider>,
  );
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(container.innerHTML).toBe("");
  expect(calls.map((c) => c.url)).toEqual(["/api/me"]);
});

test("only offers from real web pages are shown", () => {
  render(
    <Offers
      offers={[
        { platform: "Example", title: "20% off", coupon: "GOA20", description: "",
          expiry: "31 March 2027", url: "https://www.example.com/goa" },
        { platform: "Bad", title: "Script", coupon: "", description: "", expiry: "",
          url: "javascript:alert(1)" },
      ]}
    />,
  );
  const link = screen.getByRole("link", { name: /Example: 20% off/ });
  expect(link.getAttribute("rel")).toBe("noopener noreferrer nofollow");
  expect(screen.getByText("Code GOA20 · Ends 31 March 2027 · example.com")).toBeTruthy();
  expect(screen.queryByText(/Script/)).toBeNull();
});

test("no offers, no section", () => {
  const { container } = render(<Offers offers={[]} />);
  expect(container.innerHTML).toBe("");
});

const place = (name: string) => ({ name, lat: 1, lon: 2 });

test("the map asks again until every place is looked up", async () => {
  let asked = 0;
  reply = () => ({
    body: {
      center: place("Goa"),
      days: [{ day: 1, places: asked++ ? [place("Fort"), place("Beach")] : [place("Fort")] }],
      missing: asked > 1 ? ["Nowhere Cafe"] : [],
      complete: asked > 1,
    },
  });
  render(<TripMap source={`/runs/${RUN}`} />);
  expect(screen.getByText("Finding the places on the map…")).toBeTruthy();
  expect(await screen.findByText("Map with 2 places", {}, { timeout: 4000 })).toBeTruthy();
  expect(screen.getByText("Not on the map: Nowhere Cafe.")).toBeTruthy();
  expect(calls.map((c) => c.url)).toEqual([`/api/runs/${RUN}/map`, `/api/runs/${RUN}/map`]);
});

test("a map with nothing to show, and one that failed", async () => {
  reply = () => ({ body: { center: null, days: [], missing: [], complete: true } });
  render(<TripMap source={`/trips/${TRIP}`} />);
  expect(await screen.findByText("We couldn’t find this trip’s places on a map.")).toBeTruthy();
  cleanup();

  reply = () => ({ status: 500 });
  render(<TripMap source={`/trips/${TRIP}`} />);
  const again = await screen.findByRole("button", { name: "Try again" });
  reply = () => ({
    body: { center: place("Goa"), days: [{ day: 1, places: [place("Fort")] }],
            missing: [], complete: true },
  });
  await userEvent.click(again);
  expect(await screen.findByText("Map with 1 places")).toBeTruthy();
});
