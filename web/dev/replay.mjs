// Stands in for the FastAPI backend while working on the website: replays a
// made-up trip, so it needs no keys, database or sign-in and spends no AI
// quota. Everything is kept in memory.
//
//   npm run replay              then, in a second terminal: npm run dev
//   npm run replay -- 3         three times faster
//
// Open http://localhost:8000 for a list of every state a plan can be in.

import { randomUUID } from "node:crypto";
import { createServer } from "node:http";

import { HALFWAY, mapOf, PLANNING, planAfter, PROBLEMS, QUERY, REVISION } from "./sample-trip.mjs";

const PORT = 8000;
const SITE = "http://localhost:3000";
const SPEED = Number(process.argv[2]) || 1;
const TICK_MS = 100;
const NEVER = Infinity;

const user = { name: "Asha Rao", email: "asha@example.com" };
let signedIn = true;

/** Events that have already happened, or are still to come from now on. */
const OPENED = Date.now();
const stamped = (time, event) => ({ ...event, at: time / 1000 });
const past = (events, later = 0) => events.map(({ at, event }) => ({ due: 0, event: stamped(OPENED + later + at, event) }));
const stuck = (events) => events.map(({ event }) => ({ due: NEVER, event }));
const live = (events) => {
  const now = Date.now();
  return events.map(({ at, event }) => ({ due: now + at / SPEED, event: stamped(now + at / SPEED, event) }));
};

/**
 * `settled` is the status a run reaches after its last event. A run whose next
 * event is never due stays frozen there, to look at that moment for longer.
 */
const makeRun = (run) => ({ query: QUERY, plan: {}, events: [], settled: "awaiting_review", error: "", changes: 0, details: {}, ...run });

/** The change script, with the words it was asked for in. */
const revision = (comments, before = []) =>
  REVISION.map(({ at, event }) => ({
    at,
    event: event.agent === "revision_agent" && event.data
      ? { ...event, data: { ...event.data, revision_history: [...before, { comments }] } }
      : event,
  }));

const id = (digit) => String(digit).repeat(32);
const runs = new Map([
  [id(1), makeRun({ events: [...past(PLANNING.slice(0, HALFWAY)), ...stuck(PLANNING.slice(HALFWAY))] })],
  [id(2), makeRun({ events: past(PLANNING) })],
  [id(3), makeRun({
    changes: 1,
    events: [...past(PLANNING), ...past(REVISION.slice(0, 4), 90_000), ...stuck(REVISION.slice(4))],
  })],
  [id(4), makeRun({ events: past(PLANNING), settled: "approved" })],
  [id(5), makeRun({
    events: past(PLANNING.slice(0, HALFWAY)),
    settled: "failed",
    error: "The AI service has reached its usage limit. Please try again later.",
  })],
  [id(6), makeRun({ plan: PROBLEMS })],
  [id(7), makeRun({ events: stuck(PLANNING) })],
  [id("a"), makeRun({ events: stuck(PLANNING), ahead: 2 })],
  [id(8), makeRun({ changes: 1, events: [...past(PLANNING), ...past(revision("Make it 4 days"), 90_000)] })],
]);
const trips = new Map([
  [id(4), { run: id(4), created_at: "2026-12-26T10:00:00" }],
  // Someone else's, to be invited to.
  [id(9), { run: id(4), created_at: "2026-12-27T10:00:00", theirs: true }],
]);
/** What was booked and packed, and plans changed by hand, by trip. */
const bookings = new Map();
const packing = new Map();
const edited = new Map();
/** Photos, as { id, mine, by, data }, and trips to be reminded about. */
const photos = new Map();
const reminded = new Set();
const onTrip = (tripId, going) => ({
  photos: going ? (photos.get(tripId) ?? []).map(({ data: _, ...photo }) => photo) : null,
  reminders: going && reminded.has(tripId),
});
/** The people on a trip. Whoever is signed in is member 1. */
const member = (digit, name, owner = false) => ({ id: id(digit), name, owner, gone: false });
const friends = () => ({
  members: [member(2, "Ravi"), member(3, "Meera")],
  votes: [{ member: id(2), kind: "flight", option: 1 }, { member: id(3), kind: "flight", option: 1 }, { member: id(3), kind: "hotel", option: 0 }],
  expenses: [
    { id: id(1), kind: "expense", title: "Airport taxi", amount: 1900, paid_by: id(2), split_between: [id(2), id(3)], added_by: id(2) },
  ],
});
const groups = new Map([[id(9), { ...friends(), members: [member(2, "Ravi", true), member(3, "Meera")] }]]);
const groupOf = (tripId) => {
  const group = groups.get(tripId);
  return signedIn && group?.members.some((m) => m.id === id(1)) ? { me: id(1), ...group } : null;
};

/** As in backend/main.py, without its checks. */
function changeGroup(tripId, method, action, item, body) {
  const group = groups.get(tripId) ?? friends();
  groups.set(tripId, group);
  if (action === "invite") {
    if (!group.invite) group.members.unshift(member(1, body.name, true));
    group.invite = randomUUID();
  } else if (action === "members" && method === "POST") {
    group.members.push(member(1, body.name));
  } else if (action === "members") {
    group.members = group.members.filter((m) => m.id !== item);
    group.votes = group.votes.filter((v) => v.member !== item);
  } else if (action === "votes") {
    group.votes = group.votes.filter((v) => v.member !== id(1) || v.kind !== item);
    if (body.option !== null) group.votes.push({ member: id(1), kind: item, option: body.option });
  } else if (method === "POST") {
    group.expenses.push({ title: "", ...body, id: randomUUID().replaceAll("-", ""), added_by: id(1) });
  } else {
    group.expenses = group.expenses.filter((e) => e.id !== item);
  }
}

const STATES = [
  ["/live", "Watch a new plan being made"],
  [`${SITE}/plan/${id(7)}`, "Just started (frozen)"],
  [`${SITE}/plan/${id("a")}`, "Waiting in line (frozen)"],
  [`${SITE}/plan/${id(1)}`, "Halfway through planning (frozen)"],
  [`${SITE}/plan/${id(2)}`, "Ready to review"],
  [`${SITE}/plan/${id(3)}`, "Halfway through a change (frozen)"],
  [`${SITE}/plan/${id(8)}`, "Ready to review again, after a change"],
  [`${SITE}/plan/${id(4)}`, "Approved"],
  [`${SITE}/plan/${id(5)}`, "Planning stopped"],
  [`${SITE}/plan/${id(6)}`, "Ready, but over budget and with gaps"],
  [`${SITE}/plan/${id(0)}`, "Not found"],
  [`${SITE}/trip/${id(4)}`, "A saved trip (sign out to see it as a shared one)"],
  [`${SITE}/trip/${id(9)}?join=sample`, "An invite to someone else’s trip"],
  [`${SITE}/`, "Home"],
  [`${SITE}/account`, "Account"],
  [`${SITE}/admin`, "Admin page"],
];

const happened = (run) => {
  const next = run.events.findIndex(({ due }) => due > Date.now());
  return next < 0 ? run.events : run.events.slice(0, next);
};
const statusOf = (run) => (happened(run).length === run.events.length ? run.settled : "running");
const planOf = (run) => {
  const plan = { ...planAfter(happened(run), run.plan), revision_count: run.changes };
  const { return_date: back, ...filled } = run.details;
  const days = back && { days: (Date.parse(back) - Date.parse(filled.depart_date)) / 86_400_000 + 1 };
  return plan.extracted_requirements
    ? { ...plan, extracted_requirements: { ...plan.extracted_requirements, ...filled, ...days } }
    : plan;
};
const tripOf = (runId) => [...trips].find(([, trip]) => trip.run === runId)?.[0] ?? null;

const describe = (runId, run) => ({
  run_id: runId,
  query: run.query,
  status: statusOf(run),
  error: statusOf(run) === "failed" ? run.error : "",
  usage: { llm_calls: 8, input_tokens: 11840, output_tokens: 2470, total_tokens: 14310, estimated_cost_usd: 0.0061 },
  revisions_left: 5 - run.changes,
  saved_trip_id: tripOf(runId),
  bookings: bookings.get(tripOf(runId)) ?? {},
  packing: packing.get(tripOf(runId)) ?? null,
  group: groupOf(tripOf(runId)),
  ...onTrip(tripOf(runId), true),
  plan: edited.get(tripOf(runId)) ?? planOf(run),
});

/** As in backend/trip_edits.py, without its checks. */
function pick(plan, { kind, option }) {
  const { travelers = 1, days = 1 } = plan.extracted_requirements;
  const budget = { ...plan.budget_report };
  if (kind === "flight") {
    const { estimated_price, round_trip } = plan.flight_options[option];
    budget.flight_cost = estimated_price * (round_trip ? 1 : 2) * travelers;
  } else {
    budget.hotel_cost = plan.hotel_options[option].price_per_night * Math.max(days - 1, 1) * Math.ceil(travelers / 2);
  }
  budget.estimated_trip_cost = ["flight", "hotel", "food", "transport", "activities"]
    .reduce((sum, line) => sum + (budget[`${line}_cost`] ?? 0), 0);
  budget.budget_reason = `You chose the ${kind} used here. Food, local transport and activities are rough estimates.`;
  return { ...plan, edited: true, chosen: { ...plan.chosen, [kind]: option }, budget_report: budget };
}

const limits = {
  trips_left: 2,
  changes_left: 9,
  trips_per_day: 3,
  changes_per_day: 10,
  paused: false,
  resets_at: new Date(new Date().setUTCHours(24, 0, 0, 0)).toISOString(),
};

/** As in backend/admin.py. */
function overview() {
  const now = Date.now() / 1000;
  const calls = [64, 120, 88, 0, 32, 168, 96, 40, 24, 8, 0, 72, 56, 16];
  return {
    stopped: !!limits.stopped, ai_limit: 270, resets_at: limits.resets_at, backup: true,
    days: calls.map((ai_calls, ago) => ({
      day: new Date(Date.now() - ago * 86_400_000).toISOString().slice(0, 10),
      people: Math.ceil(ai_calls / 20), trips: Math.floor(ai_calls / 10), changes: Math.floor(ai_calls / 30), ai_calls,
    })),
    models: [
      { model: "groq/openai/gpt-oss-120b", calls: 36, failed: 2, tokens: 61200 },
      { model: "groq/openai/gpt-oss-20b", calls: 30, failed: 0, tokens: 48100 },
      { model: "cloudflare/openai/gpt-oss-120b", calls: 2, failed: 0, tokens: 3900 },
    ],
    queue: { working: 2, waiting: 1, at_once: 2 },
    plans: {
      asked: 42, failed: 2, typical_seconds: 84,
      latest: [
        { status: "running", error: "", asked_at: now - 20, waited: null, took: null },
        { status: "awaiting_review", error: "", asked_at: now - 400, waited: 0, took: 81 },
        { status: "failed", error: "The AI service has reached its usage limit. Please try again later.", asked_at: now - 9000, waited: 65, took: 140 },
        { status: "approved", error: "", asked_at: now - 90000, waited: 1, took: 76 },
      ],
    },
    problems: [
      { source: "run_service", message: "Run … failed (RateLimitError)", level: "error", times: 1, last_at: now - 8900 },
      { source: "geocoding", message: "Place lookup failed: ReadTimeout", level: "warning", times: 7, last_at: now - 30000 },
    ],
    people: 23, trips: 31,
    storage: { database: 61_000_000, database_limit: 1024 ** 3, photos: 54, photo_bytes: 11_200_000, photo_limit: 150 * 1024 ** 2 },
  };
}

function start(query, details = {}) {
  const runId = randomUUID().replaceAll("-", "");
  runs.set(runId, makeRun({ query, details, events: live(PLANNING) }));
  return runId;
}

function decide(run, { decision, comments }) {
  if (decision === "approve") {
    run.settled = "approved";
  } else {
    run.changes += 1;
    run.events.push(...live(revision(comments, planOf(run).revision_history)));
  }
}

function retry(run) {
  const rest = PLANNING.slice(run.events.length);
  run.settled = "awaiting_review";
  run.events.push(...live(rest.map((step) => ({ ...step, at: step.at - rest[0].at }))));
}

async function bodyOf(request) {
  let text = "";
  for await (const chunk of request) text += chunk;
  return text ? JSON.parse(text) : {};
}

function stream(request, response, run, after) {
  response.writeHead(200, {
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-transform",
  });
  let sent = Math.max(after, Number(request.headers["last-event-id"]) || 0);
  const send = () => {
    const ready = happened(run);
    for (; sent < ready.length; sent += 1) {
      response.write(`id: ${sent + 1}\nevent: agent\ndata: ${JSON.stringify(ready[sent].event)}\n\n`);
    }
    if (statusOf(run) === "running") return;
    clearInterval(timer);
    response.end(`event: end\ndata: ${JSON.stringify({ status: statusOf(run) })}\n\n`);
  };
  const timer = setInterval(send, TICK_MS);
  response.on("close", () => clearInterval(timer));
  response.write(run.ahead === undefined ? ": hello\n\n" : `event: queue\ndata: ${JSON.stringify({ ahead: run.ahead })}\n\n`);
}

async function handle(request, response) {
  const url = new URL(request.url, `http://localhost:${PORT}`);
  const reply = (status, body) => {
    response.writeHead(status, { "Content-Type": "application/json" });
    response.end(status === 204 ? undefined : JSON.stringify(body));
  };
  const redirect = (to) => {
    response.writeHead(303, { Location: to });
    response.end();
  };
  const route = `${request.method} ${url.pathname}`;

  if (route === "GET /") {
    const links = STATES.map(([href, label]) => `<li><a href="${href}">${label}</a></li>`).join("");
    response.writeHead(200, { "Content-Type": "text/html; charset=utf-8" });
    return response.end(
      `<!doctype html><title>Sample trip</title><body style="font:18px/2 system-ui;margin:2rem">
      <h1>Sample trip</h1><ul>${links}</ul>`,
    );
  }
  if (route === "GET /live") return redirect(`${SITE}/plan/${start(QUERY)}`);

  if (route === "GET /api/me") {
    return reply(200, {
      signin_available: true,
      trips_per_day: 3,
      user: signedIn ? user : null,
      limits: signedIn ? limits : null,
      admin: signedIn,
    });
  }
  if (route === "GET /api/auth/login") {
    signedIn = true;
    const next = url.searchParams.get("next") ?? "/";
    return redirect(/^\/(?!\/)/.test(next) ? SITE + next : SITE);
  }
  if (route === "POST /api/auth/logout" || route === "DELETE /api/me") {
    signedIn = false;
    return reply(204);
  }

  const [, , kind, itemId, action, item] = url.pathname.split("/");
  if (kind === "trips" && itemId) {
    const trip = trips.get(itemId);
    if (!trip) return reply(404, { detail: "Saved trip not found" });
    if (request.method === "DELETE" && !action) {
      trips.delete(itemId);
      return reply(204);
    }
    const plan = edited.get(itemId) ?? planOf(runs.get(trip.run));
    if (!action) {
      return reply(200, { trip_id: itemId, plan, mine: signedIn && !trip.theirs, group: groupOf(itemId),
        ...onTrip(itemId, signedIn && (!trip.theirs || !!groupOf(itemId))), bookings: (signedIn && bookings.get(itemId)) || {},
        packing: (signedIn && packing.get(itemId)) || null });
    }
    if (action === "map") return reply(200, mapOf(plan));
    if (!signedIn) return reply(401, { detail: "Sign in to continue" });
    if (["invite", "members", "votes", "expenses"].includes(action)) {
      changeGroup(itemId, request.method, action, item, await bodyOf(request));
      return reply(200, { group: groupOf(itemId) });
    }
    if (action === "photos") {
      const all = photos.get(itemId) ?? [];
      if (request.method === "GET") {
        response.writeHead(200, { "Content-Type": "image/jpeg" });
        return response.end(all.find((photo) => photo.id === item)?.data);
      }
      const chunks = [];
      for await (const chunk of request) chunks.push(chunk);
      photos.set(itemId, request.method === "DELETE" ? all.filter((photo) => photo.id !== item)
        : [...all, { id: randomUUID().replaceAll("-", ""), mine: true, by: "Asha", data: Buffer.concat(chunks) }]);
      return reply(200, { photos: onTrip(itemId, true).photos });
    }
    if (action === "reminders") {
      if (request.method === "PUT") reminded.add(itemId);
      else reminded.delete(itemId);
      return reply(200, { reminders: reminded.has(itemId) });
    }
    if (action === "packing") {
      packing.set(itemId, (await bodyOf(request)).items);
      return reply(200, { packing: packing.get(itemId) });
    }
    if (action === "days" || action === "choice") {
      const body = await bodyOf(request);
      edited.set(itemId, action === "choice" ? pick(plan, body) : {
        ...plan,
        edited: true,
        itinerary: plan.itinerary.map((day, i) => (i === item - 1 ? { day: day.day, ...body } : day)),
      });
      return reply(200, { plan: edited.get(itemId) });
    }
    if (action === "bookings") {
      const others = { ...bookings.get(itemId) };
      delete others[item];
      bookings.set(itemId, request.method === "PUT" ? { ...others, [item]: await bodyOf(request) } : others);
      return reply(200, bookings.get(itemId));
    }
  }

  if (!signedIn) return reply(401, { detail: "Sign in to continue" });

  if (route === "GET /api/admin") return reply(200, overview());
  if (route === "PUT /api/admin/planning") {
    const { stopped } = await bodyOf(request);
    Object.assign(limits, { stopped, paused: stopped });
    return reply(200, { stopped });
  }
  if (route === "GET /api/push-key") {
    const { publicKey } = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign"]);
    return reply(200, { key: Buffer.from(await crypto.subtle.exportKey("raw", publicKey)).toString("base64url") });
  }
  if (route === "GET /api/trips") {
    return reply(200, [...trips].filter(([trip_id, { theirs }]) => !theirs || groupOf(trip_id)).map(([trip_id, { run, created_at, theirs }]) => ({
      joined: theirs,
      trip_id,
      destination: planOf(runs.get(run)).extracted_requirements?.destination ?? "Unknown",
      created_at,
    })));
  }
  if (route === "POST /api/trips") {
    const { run_id } = await bodyOf(request);
    if (!runs.has(run_id)) return reply(404, { detail: "Trip plan not found" });
    trips.set(run_id, { run: run_id, created_at: new Date().toISOString() });
    return reply(201, { trip_id: run_id });
  }
  if (route === "POST /api/runs") {
    const { query, details } = await bodyOf(request);
    return reply(201, { run_id: start(query, details), status: "running" });
  }

  const run = kind === "runs" && runs.get(itemId);
  if (!run) return reply(404, { detail: "Trip plan not found" });
  switch (`${request.method} ${action ?? ""}`) {
    case "GET ":
      return reply(200, describe(itemId, run));
    case "GET stream":
      return stream(request, response, run, Number(url.searchParams.get("after")) || 0);
    case "GET map":
      return reply(200, mapOf(planOf(run)));
    case "POST decision":
      if (statusOf(run) !== "awaiting_review") return reply(409, { detail: "Already reviewed" });
      decide(run, await bodyOf(request));
      return reply(200, { run_id: itemId, status: statusOf(run) });
    case "POST retry":
      if (statusOf(run) !== "failed") return reply(409, { detail: "Only a failed run can be retried" });
      retry(run);
      return reply(200, { run_id: itemId, status: "running" });
    default:
      return reply(501, { detail: "The sample trip can’t do this" });
  }
}

createServer((request, response) => {
  handle(request, response).catch((error) => {
    console.error(error);
    if (!response.headersSent) response.writeHead(500);
    response.end();
  });
}).listen(PORT, "127.0.0.1", () => {
  console.log(`Replaying a sample trip. Every state: http://localhost:${PORT}`);
});
