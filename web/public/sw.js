// Keeps opened plans on the device so they work without internet, and shows
// trip reminders. The site always wins: copies are only used when it can't be
// reached, or is very slow. lib/offline.ts asks for plans to be kept.

const PAGES = "pages-v1"; // The pages themselves. No personal data.
const DATA = "data-v1"; // What the API said, and photos. Emptied on sign-out.
const FILES = "files-v1"; // Code, styles and fonts, whose names change with them.

const SLOW_MS = 12_000; // The site can need most of this to wake up.
const MAX_PAGES = 30;
const MAX_FILES = 300;

const ID = "[0-9a-f]{32}";
const KEPT_DATA = new RegExp(`^/api/(me|trips|(trips|runs)/${ID}(/map)?)$`);
const PHOTO = new RegExp(`^/api/trips/${ID}/photos/${ID}$`);
const KEPT_PAGE = new RegExp(`^/($|(trip|plan)/${ID}$)`);
const FILE = /^\/(_next\/static\/|icon|apple-touch-icon)/;

self.addEventListener("install", () => self.skipWaiting());

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (![PAGES, DATA, FILES].includes(name)) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

const wait = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

/** Save a copy that says when it was made, which the site tells people. */
async function save(name, path, response) {
  const body = await response.blob();
  const cache = await caches.open(name);
  await cache.put(path, new Response(body, {
    headers: {
      "Content-Type": response.headers.get("Content-Type") ?? "",
      "X-Saved-At": new Date().toISOString(),
    },
  }));
}

const copyOf = async (name, path) => (await caches.open(name)).match(path);
const age = (copy) => Date.now() - Date.parse(copy.headers.get("X-Saved-At"));

/** Ask the site and keep the answer. What is gone there goes here too. */
async function ask(name, path, request) {
  const response = await fetch(request);
  if (response.ok && !response.redirected) {
    if (path === "/api/me") await checkPerson(response.clone());
    await save(name, path, response.clone());
  } else if ([401, 403, 404].includes(response.status)) {
    await (await caches.open(name)).delete(path);
  }
  return response;
}

/** Someone signed out, or someone else signed in: forget the last person's. */
async function checkPerson(response) {
  const before = await copyOf(DATA, "/api/me");
  const was = before && (await before.json()).user?.email;
  if (was && was !== (await response.json()).user?.email) await caches.delete(DATA);
}

async function siteFirst(event, name, path) {
  const asking = ask(name, path, event.request);
  event.waitUntil(asking.catch(() => {}));
  const copy = await copyOf(name, path);
  if (!copy) return asking;
  const usable = asking.then((response) => (response.status < 500 ? response : copy), () => copy);
  return Promise.race([usable, wait(SLOW_MS).then(() => copy)]);
}

async function copyFirst(event, name, path) {
  const copy = await copyOf(name, path);
  if (copy) return copy;
  const response = await fetch(event.request);
  if (response.ok) event.waitUntil(save(name, path, response.clone()));
  return response;
}

const NOT_KEPT = `<!doctype html><html lang="en-IN"><meta charset="utf-8">
<meta name="viewport" content="width=device-width"><title>You’re offline | AI Travel Company</title>
<body style="font:1.125rem/1.5 system-ui;max-width:32rem;margin:3rem auto;padding:0 1rem;color-scheme:light dark">
<h1>You’re offline</h1><p>This page isn’t saved on this device. Approved plans you opened here before still work.</p>
<p><a href="/">See your trips</a></p>`;

async function page(event, path) {
  try {
    return KEPT_PAGE.test(path) ? await siteFirst(event, PAGES, path) : await fetch(event.request);
  } catch {
    return new Response(NOT_KEPT, { status: 503, headers: { "Content-Type": "text/html; charset=utf-8" } });
  }
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const { origin, pathname } = new URL(request.url);
  if (request.method !== "GET" || origin !== self.location.origin) return;
  if (request.mode === "navigate") {
    // Signing in, PDFs and calendar files need the site.
    if (!pathname.startsWith("/api/")) event.respondWith(page(event, pathname));
  } else if (KEPT_DATA.test(pathname)) event.respondWith(siteFirst(event, DATA, pathname));
  else if (PHOTO.test(pathname)) event.respondWith(copyFirst(event, DATA, pathname));
  else if (FILE.test(pathname)) event.respondWith(copyFirst(event, FILES, pathname));
});

// ── Keeping a plan ──────────────────────────────────────────────────────────

async function keepFiles(paths) {
  const cache = await caches.open(FILES);
  await Promise.all(paths.map(async (path) => {
    if (!FILE.test(path) || (await cache.match(path))) return;
    const response = await fetch(path);
    if (response.ok) await save(FILES, path, response);
  }));
}

const filesIn = (html) => [...new Set(html.match(/\/_next\/static\/[^"'\\\s<>)]+/g) ?? [])];

async function keep({ page: path, data = [], files = [], changed = false }) {
  for (const item of data) {
    if (!KEPT_DATA.test(item)) continue;
    const copy = await copyOf(DATA, item);
    if (!copy || changed || age(copy) > 60_000) await ask(DATA, item, item);
  }
  await keepPhotos(data);
  if (KEPT_PAGE.test(path)) {
    const copy = await copyOf(PAGES, path);
    if (!copy || age(copy) > 60_000) await ask(PAGES, path, path);
    const html = await (await copyOf(PAGES, path))?.text();
    await keepFiles([...files, ...filesIn(html ?? "")]);
  }
  await tidy();
  return !!(await copyOf(PAGES, path)) && !!(await copyOf(DATA, data[0]));
}

/** The plan's photos, without the ones that were deleted. */
async function keepPhotos(data) {
  const cache = await caches.open(DATA);
  for (const item of data) {
    const trip = item.match(new RegExp(`^/api/(?:trips|runs)/(${ID})$`)) && (await copyOf(DATA, item));
    if (!trip) continue;
    const { trip_id, saved_trip_id, photos } = await trip.json();
    const base = `/api/trips/${trip_id ?? saved_trip_id}/photos/`;
    const wanted = (photos ?? []).map(({ id }) => base + id);
    for (const { url } of await cache.keys()) {
      const { pathname } = new URL(url);
      if (pathname.startsWith(base) && !wanted.includes(pathname)) await cache.delete(pathname);
    }
    for (const path of wanted) {
      if (await cache.match(path)) continue;
      const response = await fetch(path);
      if (response.ok) await save(DATA, path, response);
    }
  }
}

/** Don't fill the device: drop the oldest plans, then code no plan needs. */
async function tidy() {
  const pages = await caches.open(PAGES);
  const data = await caches.open(DATA);
  const kept = await Promise.all((await pages.keys()).map(async (key) => ({ key, age: age(await pages.match(key)) })));
  kept.sort((a, b) => a.age - b.age);
  for (const { key } of kept.slice(MAX_PAGES)) {
    const [id] = new URL(key.url).pathname.match(new RegExp(ID)) ?? [];
    await pages.delete(key);
    for (const entry of id ? await data.keys() : []) {
      if (entry.url.includes(id)) await data.delete(entry);
    }
  }
  const files = await caches.open(FILES);
  const all = await files.keys();
  if (all.length <= MAX_FILES) return;
  const needed = new Set();
  for (const key of await pages.keys()) filesIn(await (await pages.match(key)).text()).forEach((path) => needed.add(path));
  for (const key of all.slice(0, all.length - MAX_FILES)) {
    if (!needed.has(new URL(key.url).pathname)) await files.delete(key);
  }
}

async function forget(path) {
  const [id] = path.match(new RegExp(ID)) ?? [];
  if (!id) return;
  for (const name of [PAGES, DATA]) {
    const cache = await caches.open(name);
    for (const key of await cache.keys()) if (key.url.includes(id)) await cache.delete(key);
  }
}

self.addEventListener("message", (event) => {
  const { keep: wanted, forget: path } = event.data ?? {};
  if (wanted) {
    event.waitUntil(keep(wanted).catch(() => false).then((kept) => event.ports[0]?.postMessage(kept)));
  }
  if (path) event.waitUntil(forget(path));
});

// ── Reminders ───────────────────────────────────────────────────────────────

self.addEventListener("push", (event) => {
  const { title, body, url } = event.data?.json() ?? {};
  // Browsers require every message to be shown.
  event.waitUntil(self.registration.showNotification(title ?? "Your trip", {
    body, tag: url, icon: "/icon-192.png", badge: "/badge.png", data: { url },
  }));
});

self.addEventListener("notificationclick", (event) => {
  event.notification.close();
  const url = new URL(event.notification.data?.url ?? "/", self.location.origin);
  event.waitUntil((async () => {
    const open = await self.clients.matchAll({ type: "window" });
    const there = open.find((client) => new URL(client.url).pathname === url.pathname);
    await (there ? there.focus() : self.clients.openWindow(url.pathname));
  })());
});
