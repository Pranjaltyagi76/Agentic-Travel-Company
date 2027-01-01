// @vitest-environment node
import { readFileSync } from "node:fs";
import { beforeEach, expect, test, vi } from "vitest";

// Runs the real worker against a pretend browser and site.

const SITE = "https://site.example";
const ID = "a".repeat(32);
const PHOTO = "b".repeat(32);

class FakeCache {
  entries = new Map<string, Response>();
  key = (at: string | { url: string }) => new URL(typeof at === "string" ? at : at.url, SITE).href;
  match = async (at: string) => this.entries.get(this.key(at))?.clone();
  put = async (at: string, response: Response) => void this.entries.set(this.key(at), response);
  delete = async (at: string) => this.entries.delete(this.key(at));
  keys = async () => [...this.entries.keys()].map((url) => ({ url }));
}

let stores: Map<string, FakeCache>;
let site: Record<string, { status?: number; body?: unknown }>;
let online: boolean;
let asked: string[];
let on: Record<string, (event: unknown) => void>;

beforeEach(() => {
  stores = new Map();
  online = true;
  asked = [];
  on = {};
  site = {
    "/api/me": { body: { user: { email: "asha@example.com" } } },
    [`/api/trips/${ID}`]: { body: { trip_id: ID, photos: [{ id: PHOTO }] } },
    [`/api/trips/${ID}/map`]: { body: {} },
    [`/api/trips/${ID}/photos/${PHOTO}`]: { body: "jpeg" },
    [`/trip/${ID}`]: { body: '<script src="/_next/static/a.js"></script>' },
    "/_next/static/a.js": { body: "code" },
  };
  const caches = {
    open: async (name: string) => stores.get(name) ?? stores.set(name, new FakeCache()).get(name),
    keys: async () => [...stores.keys()],
    delete: async (name: string) => stores.delete(name),
  };
  const fetch = async (to: string | { url: string }) => {
    const path = new URL(typeof to === "string" ? to : to.url, SITE).pathname;
    asked.push(path);
    if (!online) throw new TypeError("offline");
    const { status = 200, body = "" } = site[path] ?? { status: 404 };
    return new Response(typeof body === "string" ? body : JSON.stringify(body), { status });
  };
  const self = {
    location: { origin: SITE }, skipWaiting() {}, clients: { claim() {} },
    addEventListener: (name: string, handler: (event: unknown) => void) => void (on[name] = handler),
  };
  new Function("self", "caches", "fetch", readFileSync("public/sw.js", "utf8"))(self, caches, fetch);
});

/** What the page would get, or undefined if the worker stays out of it. */
async function get(path: string, mode = "cors", method = "GET") {
  let answer: Promise<Response> | undefined;
  const later: Promise<unknown>[] = [];
  on.fetch({
    request: { url: SITE + path, mode, method },
    respondWith: (response: Promise<Response>) => (answer = response),
    waitUntil: (work: Promise<unknown>) => later.push(work),
  });
  const response = await answer;
  await Promise.all(later);
  return response;
}

async function keep(changed = false) {
  const reply = vi.fn();
  let work: Promise<unknown> | undefined;
  on.message({
    data: { keep: { page: `/trip/${ID}`, data: [`/api/trips/${ID}`, `/api/trips/${ID}/map`], changed } },
    ports: [{ postMessage: reply }], waitUntil: (job: Promise<unknown>) => (work = job),
  });
  await work;
  return reply.mock.calls[0][0];
}

test("a kept plan opens whole without internet, and says it is a copy", async () => {
  expect(await keep()).toBe(true);
  online = false;
  expect(await (await get(`/trip/${ID}`, "navigate"))!.text()).toContain("a.js");
  expect(await (await get("/_next/static/a.js"))!.text()).toBe("code");
  expect(await (await get(`/api/trips/${ID}/photos/${PHOTO}`))!.text()).toBe("jpeg");
  const trip = await get(`/api/trips/${ID}`);
  expect((await trip!.json()).trip_id).toBe(ID);
  expect(Date.parse(trip!.headers.get("X-Saved-At")!)).toBeGreaterThan(Date.now() - 5000);
});

test("online, the site's answer wins and refreshes the copy", async () => {
  await keep();
  site[`/api/trips/${ID}`] = { body: { trip_id: ID, edited: true } };
  const fresh = await get(`/api/trips/${ID}`);
  expect((await fresh!.json()).edited).toBe(true);
  expect(fresh!.headers.get("X-Saved-At")).toBeNull();
  online = false;
  expect((await (await get(`/api/trips/${ID}`))!.json()).edited).toBe(true);
});

test("when the site is broken, the copy is used", async () => {
  await keep();
  site[`/api/trips/${ID}`] = { status: 503 };
  expect((await get(`/api/trips/${ID}`))!.headers.get("X-Saved-At")).toBeTruthy();
});

test("what was deleted on the site goes from the device", async () => {
  await keep();
  site[`/api/trips/${ID}`] = { body: { trip_id: ID, photos: [] } };
  await keep(true);
  online = false;
  await expect(get(`/api/trips/${ID}/photos/${PHOTO}`)).rejects.toThrow();
  online = true;
  site[`/api/trips/${ID}`] = { status: 404 };
  expect((await get(`/api/trips/${ID}`))!.status).toBe(404);
  online = false;
  await expect(get(`/api/trips/${ID}`)).rejects.toThrow();
});

test.each([["signing out", null], ["someone else signing in", { email: "ravi@example.com" }]])(
  "%s removes the last person's copies", async (_, user) => {
    await get("/api/me");
    await keep();
    await get("/api/me"); // Still the same person: nothing is lost.
    expect(stores.get("data-v1")!.entries.size).toBe(4);
    site["/api/me"] = { body: { user } };
    await get("/api/me");
    expect([...stores.get("data-v1")!.entries.keys()]).toEqual([`${SITE}/api/me`]);
  });

test("pages that were never opened say so offline", async () => {
  online = false;
  const page = await get(`/trip/${"c".repeat(32)}`, "navigate");
  expect(page!.status).toBe(503);
  expect(await page!.text()).toContain("You’re offline");
});

test("changes, sign-in, live progress and downloads go straight to the site", async () => {
  expect(await get(`/api/trips/${ID}`, "cors", "DELETE")).toBeUndefined();
  expect(await get("/api/auth/login", "navigate")).toBeUndefined();
  expect(await get(`/api/runs/${ID}/stream`)).toBeUndefined();
  expect(await get(`/api/trips/${ID}/pdf`, "navigate")).toBeUndefined();
  expect(asked).toEqual([]);
});
