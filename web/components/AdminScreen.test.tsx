import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import type { Overview } from "@/lib/types";

import { AdminScreen } from "./AdminScreen";

let now: Overview;
let status: number;
let sent: unknown[];

beforeEach(() => {
  status = 200;
  sent = [];
  now = {
    stopped: false, ai_limit: 270, resets_at: "2027-01-02T00:00:00+00:00", backup: true,
    days: [{ day: "2027-01-01", people: 1, trips: 3, changes: 1, ai_calls: 260 }],
    models: [{ model: "cloudflare/openai/gpt-oss-120b", calls: 4, failed: 1, tokens: 1200 }],
    queue: { working: 2, waiting: 1, at_once: 2 },
    plans: {
      asked: 9, failed: 1, typical_seconds: 84,
      latest: [{ status: "failed", error: "Too busy.", asked_at: 1_798_770_000, waited: 65, took: null }],
    },
    problems: [{ source: "run_service", message: "Run … failed (RateLimitError)", level: "error", times: 2, last_at: 1_798_770_000 }],
    people: 23, trips: 31,
    storage: { database: 52_428_800, database_limit: 1_073_741_824, photos: 1, photo_bytes: 0, photo_limit: 157_286_400 },
  };
  vi.stubGlobal("fetch", async (url: string, init: RequestInit = {}) => {
    if (init.method === "PUT") {
      const body = JSON.parse(init.body as string);
      sent.push([url, body]);
      now = { ...now, ...body };
    }
    return new Response(JSON.stringify(url === "/api/admin" ? now : {}), { status });
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const part = (name: string) => screen.findByRole("region", { name });

test("shows how the site is doing", async () => {
  render(<AdminScreen />);
  expect((await part("Today")).textContent).toMatch(/3 new trips.*1 change, by 1 person.*260 of 270/);
  expect((await part("Plans this week")).textContent).toMatch(/1 of 9 failed/);
  expect((await part("Planning")).textContent).toMatch(/2 of 2 plans being made, 1 waiting/);
  expect((await part("Storage")).textContent).toMatch(/50 MB of 1,024 MB/);
  expect((await part("AI today")).textContent).toMatch(/Cloudflare gpt-oss-120b/);
  expect(within(await part("Problems in the last 7 days")).getByText(/Run … failed/)).toBeTruthy();
  expect(within(await part("Latest plans")).getByText("Too busy.")).toBeTruthy();
});

test("says when nothing has happened yet, and when the second provider is missing", async () => {
  now = { ...now, models: [], problems: [], backup: false, plans: { asked: 0, failed: 0, typical_seconds: null, latest: [] } };
  render(<AdminScreen />);
  expect(await screen.findByText("Nothing went wrong.")).toBeTruthy();
  expect(screen.getByText(/second AI provider isn’t set up/)).toBeTruthy();
  expect(screen.getByText("No AI calls yet today.")).toBeTruthy();
});

test("planning can be stopped and allowed again", async () => {
  render(<AdminScreen />);
  await userEvent.click(await screen.findByRole("button", { name: "Stop planning for everyone" }));
  expect(await screen.findByText("Stopped")).toBeTruthy();
  await userEvent.click(screen.getByRole("button", { name: "Allow planning again" }));
  expect(await screen.findByText("On")).toBeTruthy();
  expect(sent).toEqual([["/api/admin/planning", { stopped: true }], ["/api/admin/planning", { stopped: false }]]);
});

test.each([[401, "Sign in to see this page"], [404, "We can’t find this page"], [500, "We couldn’t load this page"]])(
  "answers %i with a clear page", async (code, title) => {
    status = code;
    render(<AdminScreen />);
    expect(await screen.findByRole("heading", { name: title })).toBeTruthy();
  });
