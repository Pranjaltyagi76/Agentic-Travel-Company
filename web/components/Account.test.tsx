import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AccountProvider } from "@/lib/account";
import type { Me } from "@/lib/types";

import { AccountLink } from "./AccountLink";
import { AccountScreen } from "./AccountScreen";
import { RequestForm } from "./RequestForm";

const push = vi.fn();
vi.mock("next/navigation", () => ({
  useRouter: () => ({ push }),
  usePathname: () => "/plan/abc",
}));

const signIn = vi.fn();
vi.mock("@/lib/account", async (actual) => ({
  ...(await actual<typeof import("@/lib/account")>()),
  signIn: (next: string) => signIn(next),
}));

const RESETS = "2026-12-27T00:00:00+00:00";
const SIGNED_OUT: Me = { signin_available: true, trips_per_day: 3, user: null, limits: null };
const signedIn = (limits: Partial<NonNullable<Me["limits"]>> = {}): Me => ({
  ...SIGNED_OUT,
  user: { name: "Asha", email: "asha@example.com" },
  limits: { trips_left: 3, changes_left: 10, trips_per_day: 3, changes_per_day: 10,
            paused: false, resets_at: RESETS, ...limits },
});

let me: Me;
let calls: { url: string; method: string }[];
let reply: (url: string, method: string) => { status?: number; body?: unknown };

beforeEach(() => {
  sessionStorage.clear();
  me = SIGNED_OUT;
  calls = [];
  reply = () => ({ status: 201, body: { run_id: "r".repeat(32), status: "running" } });
  push.mockReset();
  signIn.mockReset();
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    const method = init.method ?? "GET";
    calls.push({ url, method });
    const { status = 200, body = {} } = url === "/api/me" ? { body: me } : reply(url, method);
    return new Response(status === 204 ? null : JSON.stringify(body), { status });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const withAccount = (node: React.ReactNode) => render(<AccountProvider>{node}</AccountProvider>);

async function typeTrip(text = "3 days in Goa") {
  await userEvent.type(screen.getByLabelText("Describe your trip"), text);
  await userEvent.click(screen.getByRole("button", { name: "Plan my trip" }));
}

test("signed out, planning goes through Google and keeps what was typed", async () => {
  withAccount(<RequestForm />);
  expect(await screen.findByText(/You’ll sign in with Google first. Everyone can plan 3 trips a day./))
    .toBeTruthy();
  await userEvent.type(screen.getByLabelText("Travellers"), "3");
  await typeTrip();
  expect(signIn).toHaveBeenCalledWith("/");
  expect(JSON.parse(sessionStorage.getItem("ait.draft")!)).toMatchObject({
    query: "3 days in Goa", details: { travelers: "3" },
  });
  expect(calls.map((c) => c.url)).toEqual(["/api/me"]);

  // Back from Google, signed in: the trip is still there, ready to send.
  cleanup();
  me = signedIn({ trips_left: 2 });
  withAccount(<RequestForm />);
  expect(await screen.findByText("You’re signed in. Check your trip, then plan it.")).toBeTruthy();
  expect((screen.getByLabelText("Describe your trip") as HTMLTextAreaElement).value).toBe(
    "3 days in Goa",
  );
  expect((screen.getByLabelText("Travellers") as HTMLInputElement).value).toBe("3");
  expect(document.activeElement?.textContent).toBe("Plan my trip");
  expect(screen.getByText(/You have 2 trips left today. More from 5:30 am India time./))
    .toBeTruthy();
  expect(sessionStorage.getItem("ait.draft")).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "Plan my trip" }));
  await waitFor(() => expect(push).toHaveBeenCalledWith(`/plan/${"r".repeat(32)}`));
});

test("a cancelled sign-in says so", async () => {
  withAccount(<RequestForm signin="cancelled" />);
  expect(screen.getByRole("alert").textContent).toMatch(/didn’t finish signing in/);
});

test("today's trips used up: we say when they come back, and send nothing", async () => {
  me = signedIn({ trips_left: 0 });
  withAccount(<RequestForm />);
  await screen.findByText(/You’ve used all of today’s new trips/);
  await typeTrip();
  expect(screen.getByRole("alert").textContent).toBe(
    "You’ve used all of today’s new trips. You can plan more after 5:30 am India time.",
  );
  expect(calls.filter((c) => c.method === "POST")).toEqual([]);
});

test("the server's limit wins when it says no", async () => {
  me = signedIn();
  reply = () => ({ status: 429, body: { limit: "everyone", resets_at: RESETS } });
  withAccount(<RequestForm />);
  await screen.findByText(/You have 3 trips left today/);
  await typeTrip();
  expect((await screen.findByRole("alert")).textContent).toBe(
    "Planning is paused for everyone until 5:30 am India time: today’s free AI allowance is used up.",
  );
  expect(push).not.toHaveBeenCalled();
});

test("the header offers sign-in, then the account", async () => {
  withAccount(<AccountLink />);
  const link = await screen.findByRole("link", { name: "Sign in" });
  expect(link.getAttribute("href")).toBe("/api/auth/login?next=%2Fplan%2Fabc");
  cleanup();
  me = signedIn();
  withAccount(<AccountLink />);
  expect((await screen.findByRole("link", { name: "Your account" })).getAttribute("href")).toBe(
    "/account",
  );
});

test("no sign-in link when sign-in isn't set up", async () => {
  me = { ...SIGNED_OUT, signin_available: false };
  const { container } = withAccount(<AccountLink />);
  await waitFor(() => expect(calls).toHaveLength(1));
  expect(container.innerHTML).toBe("");
});

test("the account page shows today's limits and can sign out", async () => {
  me = signedIn({ trips_left: 1, changes_left: 4 });
  reply = () => ({ status: 204 });
  withAccount(<AccountScreen />);
  expect(await screen.findByText("1 new trip left of 3")).toBeTruthy();
  expect(screen.getByText("4 changes left of 10")).toBeTruthy();
  expect(screen.getByText("These start again at 5:30 am India time every day.")).toBeTruthy();

  await userEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
  expect(calls).toContainEqual({ url: "/api/auth/logout", method: "POST" });
});

test("deleting the account asks first", async () => {
  me = signedIn();
  reply = () => ({ status: 204 });
  withAccount(<AccountScreen />);
  await userEvent.click(await screen.findByRole("button", { name: "Delete my account" }));
  expect(screen.getByText(/You can’t undo this/)).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Keep my account" }));
  expect(calls.filter((c) => c.method === "DELETE")).toEqual([]);

  await userEvent.click(screen.getByRole("button", { name: "Delete my account" }));
  await userEvent.click(screen.getByRole("button", { name: "Delete everything" }));
  await waitFor(() => expect(push).toHaveBeenCalledWith("/"));
  expect(calls).toContainEqual({ url: "/api/me", method: "DELETE" });
});

test("signed out, the account page offers sign-in", async () => {
  withAccount(<AccountScreen />);
  expect(await screen.findByRole("heading", { name: "You’re not signed in" })).toBeTruthy();
  expect(screen.getByRole("link", { name: "Sign in with Google" }).getAttribute("href")).toBe(
    "/api/auth/login?next=%2Faccount",
  );
});

test("when an admin has stopped planning, it says so without naming a time", async () => {
  me = signedIn({ paused: true, stopped: true });
  withAccount(<RequestForm />);
  expect(await screen.findByText(/paused for everyone at the moment/)).toBeTruthy();
  await typeTrip();
  expect(screen.getByRole("alert").textContent).toMatch(/Try again later/);
  expect(calls.filter(({ method }) => method === "POST")).toEqual([]);
});

test("only admins get a link to the admin page", async () => {
  me = { ...signedIn(), admin: true };
  withAccount(<AccountScreen />);
  expect((await screen.findByRole("link", { name: "See how it’s doing" })).getAttribute("href")).toBe("/admin");
  cleanup();
  me = signedIn();
  withAccount(<AccountScreen />);
  await screen.findByRole("heading", { name: "Today" });
  expect(screen.queryByRole("link", { name: "See how it’s doing" })).toBeNull();
});
