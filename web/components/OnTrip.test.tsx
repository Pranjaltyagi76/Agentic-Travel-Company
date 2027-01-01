import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { addDays, today } from "@/lib/details";
import { installPrompt } from "@/lib/install";
import { savedCopy } from "@/lib/offline";
import * as push from "@/lib/push";
import type { Photo, Plan } from "@/lib/types";

import { OfflineBar } from "./OfflineBar";
import { SharedTrip } from "./SharedTrip";

vi.mock("./TripMap", () => ({ TripMap: () => null }));
vi.mock("@/lib/shrink", () => ({
  shrink: async (file: File) => {
    if (file.name.endsWith(".txt")) throw new Error();
    return new Blob(["small"], { type: "image/jpeg" });
  },
}));
vi.mock("@/lib/push", () => ({ canPush: vi.fn(), currentPush: vi.fn(), startPush: vi.fn(), stopPush: vi.fn() }));

const TRIP = "b".repeat(32);
const DEVICE = { endpoint: "https://push.example/1", keys: { p256dh: "k", auth: "a" } };
const mine = (id: string): Photo => ({ id, mine: true, by: "" });
let plan: Plan;
let trip: Record<string, unknown>;
let sent: { url: string; method: string; body: unknown }[];
let answer: (url: string, method: string) => { status?: number; body?: unknown };
let headers: Record<string, string>;

beforeEach(() => {
  plan = { extracted_requirements: { destination: "Goa", depart_date: addDays(today(), 10), days: 3 } };
  trip = { mine: true, bookings: {}, photos: [], reminders: false };
  sent = [];
  headers = {};
  answer = () => ({});
  vi.mocked(push.canPush).mockReturnValue(true);
  vi.mocked(push.currentPush).mockResolvedValue(null);
  vi.mocked(push.startPush).mockResolvedValue({ toJSON: () => DEVICE } as unknown as PushSubscription);
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    if (method === "GET") return new Response(JSON.stringify({ trip_id: TRIP, plan, ...trip }), { headers });
    sent.push({ url: url.replace(`/api/trips/${TRIP}`, ""), method, body: init.body });
    const { status = 200, body = {} } = answer(url, method);
    return new Response(JSON.stringify(body), { status });
  });
});

afterEach(() => {
  cleanup();
  installPrompt.set(undefined);
  savedCopy.set(undefined);
  vi.unstubAllGlobals();
});

const part = (name: string) => screen.findByRole("region", { name });
const pick = (region: HTMLElement, ...names: string[]) =>
  fireEvent.change(within(region).getByLabelText("Photos to add"), { target: { files: names.map((name) => new File(["x"], name)) } });

test("photos are made small, added one by one, and can be deleted", async () => {
  render(<SharedTrip id={TRIP} />);
  const photos = await part("Trip photos");
  let count = 0;
  answer = (_, method) => {
    count += method === "POST" ? 1 : -1;
    return { body: { photos: Array.from({ length: count }, (_, i) => mine(`p${i}`)) } };
  };
  pick(photos, "a.jpg", "notes.txt", "b.jpg");
  expect(await within(photos).findByText("2 of 12 photos")).toBeTruthy();
  expect(sent.map(({ url, body }) => [url, (body as Blob).type])).toEqual(Array(2).fill(["/photos", "image/jpeg"]));
  expect(within(photos).getByRole("alert").textContent).toBe("We couldn’t read notes.txt. Try a JPEG or PNG photo.");
  expect(within(photos).getByAltText("Photo 1, added by you").getAttribute("src")).toBe(`/api/trips/${TRIP}/photos/p0`);

  await userEvent.click(within(photos).getByRole("button", { name: /^Delete: Photo 2/ }));
  await userEvent.click(within(photos).getByRole("button", { name: "Delete" }));
  expect(sent.at(-1)).toMatchObject({ url: "/photos/p1", method: "DELETE" });
  expect(await within(photos).findByText("1 of 12 photos")).toBe(document.activeElement);
});

test("a full trip, and full storage, are explained", async () => {
  trip.photos = Array.from({ length: 11 }, (_, i) => mine(`p${i}`));
  answer = () => ({ status: 507 });
  render(<SharedTrip id={TRIP} />);
  const photos = await part("Trip photos");
  pick(photos, "a.jpg", "b.jpg");
  expect((await within(photos).findByRole("alert")).textContent)
    .toMatch(/room for 12 photos.*Our free photo space is full/);
  expect(sent).toHaveLength(1);
});

test("in a group, only your own photos can be deleted", async () => {
  Object.assign(trip, {
    mine: false, photos: [mine("p0"), { id: "p1", mine: false, by: "Ravi" }],
    group: { me: "a", votes: [], expenses: [], members: [{ id: "a", name: "Asha" }, { id: "r", name: "Ravi", owner: true }] },
  });
  render(<SharedTrip id={TRIP} />);
  const photos = await part("Trip photos");
  expect(within(photos).getByAltText("Photo 2, added by Ravi")).toBeTruthy();
  expect(within(photos).getAllByRole("button", { name: /^Delete/ })).toHaveLength(1);
});

test("the share link shows no photos or reminders", async () => {
  Object.assign(trip, { mine: false, photos: null });
  render(<SharedTrip id={TRIP} />);
  await part("Flights");
  expect(screen.queryByText("Trip photos")).toBeNull();
  expect(screen.queryByText("Reminders")).toBeNull();
});

test("reminders turn on for this device, and off again", async () => {
  answer = (_, method) => ({ body: { reminders: method === "PUT" } });
  render(<SharedTrip id={TRIP} />);
  const onTrip = await part("On your trip");
  await userEvent.click(within(onTrip).getByRole("button", { name: "Turn on reminders" }));
  expect(await within(onTrip).findByText("On for this device")).toBeTruthy();
  expect(sent[0]).toEqual({ url: "/reminders", method: "PUT", body: JSON.stringify(DEVICE) });
  await userEvent.click(within(onTrip).getByRole("button", { name: "Turn off" }));
  expect(await within(onTrip).findByRole("button", { name: "Turn on reminders" })).toBeTruthy();
  expect(sent[1].method).toBe("DELETE");
});

test("blocked notifications are explained, and nothing is sent", async () => {
  vi.mocked(push.startPush).mockResolvedValue(null);
  render(<SharedTrip id={TRIP} />);
  await userEvent.click(await screen.findByRole("button", { name: "Turn on reminders" }));
  expect((await screen.findByRole("alert")).textContent).toMatch(/Notifications are blocked/);
  expect(sent).toEqual([]);
});

test("no reminders for trips that are over or have no dates", async () => {
  for (const depart_date of [addDays(today(), -3), undefined]) {
    plan = { extracted_requirements: { destination: "Goa", depart_date, days: 3 } };
    render(<SharedTrip id={TRIP} />);
    await part("Trip photos");
    expect(screen.queryByText("Reminders")).toBeNull();
    cleanup();
  }
});

test("the install button appears when the browser offers it", async () => {
  render(<><OfflineBar /><SharedTrip id={TRIP} /></>);
  const onTrip = await part("On your trip");
  expect(within(onTrip).queryByRole("button", { name: "Install" })).toBeNull();
  const offer = Object.assign(new Event("beforeinstallprompt"), { prompt: vi.fn(async () => {}) });
  act(() => void window.dispatchEvent(offer));
  await userEvent.click(within(onTrip).getByRole("button", { name: "Install" }));
  expect(offer.prompt).toHaveBeenCalledOnce();
  expect(within(onTrip).queryByRole("button", { name: "Install" })).toBeNull();
});

test("a saved copy says so until the site answers again", async () => {
  headers = { "X-Saved-At": "2027-01-01T13:35:00Z" };
  render(<><OfflineBar /><SharedTrip id={TRIP} /></>);
  expect(await screen.findByText(/copy saved on this device on/)).toBeTruthy();
  await part("Trip photos");
  headers = {};
  act(() => void window.dispatchEvent(new Event("online")));
  await waitFor(() => expect(screen.queryByText(/copy saved on this device on/)).toBeNull());
});
