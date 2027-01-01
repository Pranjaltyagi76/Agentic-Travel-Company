import { changes, forgetPlan, savedCopy } from "./offline";
import type { AgentEvent, Booking, BookingKind, Bookings, Day, Group, Limit, MapData, Me, NewExpense, Overview, PackingItem, Photo, Plan, Run, RunStatus, SavedTrip } from "./types";

/**
 * The server answered, but refused. `status` is the HTTP status code; a 429
 * also says which daily `limit` was reached and when it resets.
 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly limit?: Limit,
    readonly resetsAt?: string,
  ) {
    super(`Request failed with status ${status}`);
  }
}

/** What to say when something the person changed couldn't be saved. */
export const saveProblem = (error: unknown) =>
  error instanceof ApiError && error.status === 401
    ? "Your sign-in has ended. Reload the page to sign in again."
    : "That didn’t go through. Check your connection and try again.";

type Options = { method?: "POST" | "PUT" | "DELETE"; body?: unknown };

async function request<T>(path: string, options: Options = {}): Promise<T> {
  const { body } = options;
  const method = options.method ?? (body !== undefined ? "POST" : "GET");
  const response = await fetch(`/api${path}`, {
    cache: "no-store",
    method,
    headers: body instanceof Blob ? { "Content-Type": body.type }
      : body !== undefined ? { "Content-Type": "application/json" } : {},
    ...(body !== undefined && { body: body instanceof Blob ? body : JSON.stringify(body) }),
  });
  // Only copies kept by public/sw.js say when they were saved.
  savedCopy.set(response.headers.get("X-Saved-At") ?? undefined);
  if (!response.ok) {
    const problem = await response.json().catch(() => ({}));
    throw new ApiError(response.status, problem.limit, problem.resets_at);
  }
  if (method !== "GET") changes.set(changes.get() + 1);
  return response.status === 204 ? (undefined as T) : response.json();
}

export const getMe = () => request<Me>("/me");

/** Where to send the browser to sign in with Google, then return to `next`. */
export const loginUrl = (next: string) => `/api/auth/login?next=${encodeURIComponent(next)}`;

export const signOut = () => request<void>("/auth/logout", { body: {} });

export const deleteAccount = () => request<void>("/me", { method: "DELETE" });

export const getOverview = () => request<Overview>("/admin");

/** Stop all planning, or allow it again. */
export const stopPlanning = (stopped: boolean) =>
  request<{ stopped: boolean }>("/admin/planning", { method: "PUT", body: { stopped } });

type Status = { run_id: string; status: RunStatus };

/** `details` are the fields filled in beside the request. */
export const createRun = (query: string, details: object = {}) =>
  request<Status>("/runs", { body: { query, details } });

export const getRun = (id: string) => request<Run>(`/runs/${id}`);

export const approve = (id: string) =>
  request<Status>(`/runs/${id}/decision`, { body: { decision: "approve" } });

export const requestChanges = (id: string, comments: string) =>
  request<Status>(`/runs/${id}/decision`, {
    body: { decision: "revise", comments },
  });

export const retry = (id: string) => request<Status>(`/runs/${id}/retry`, { body: {} });

export const streamUrl = (id: string, after: number) =>
  `/api/runs/${id}/stream?after=${after}`;

/** Everything the agents did on a plan that has finished, oldest first. */
export const getEvents = (id: string, signal: AbortSignal) =>
  new Promise<AgentEvent[]>((resolve, reject) => {
    const events: AgentEvent[] = [];
    const source = new EventSource(streamUrl(id, 0));
    source.addEventListener("agent", (message) => events.push(JSON.parse(message.data)));
    source.addEventListener("end", () => {
      source.close();
      resolve(events);
    });
    source.onerror = () => {
      source.close();
      reject(new Error("The connection was lost"));
    };
    signal.addEventListener("abort", () => source.close());
  });

/** A plan's own address in the API: a run, or a saved trip. */
export type PlanSource = `/runs/${string}` | `/trips/${string}`;

export const getMap = (source: PlanSource) => request<MapData>(`${source}/map`);

export const pdfUrl = (source: PlanSource) => `/api${source}/pdf`;

export const calendarUrl = (source: PlanSource) => `/api${source}/calendar`;

export const saveTrip = (runId: string) =>
  request<{ trip_id: string }>("/trips", { body: { run_id: runId } });

export const listTrips = () => request<SavedTrip[]>("/trips");

export const deleteTrip = async (id: string) => {
  await request<void>(`/trips/${id}`, { method: "DELETE" });
  void forgetPlan(`/trip/${id}`);
};

export const getTrip = (id: string) =>
  request<{
    trip_id: string;
    plan: Plan;
    mine?: boolean;
    bookings?: Bookings;
    packing?: PackingItem[] | null;
    group?: Group | null;
    photos?: Photo[] | null;
    reminders?: boolean;
  }>(`/trips/${id}`);

export const book = (tripId: string, kind: BookingKind, booking: Booking) =>
  request<Bookings>(`/trips/${tripId}/bookings/${kind}`, { method: "PUT", body: booking });

export const unbook = (tripId: string, kind: BookingKind) =>
  request<Bookings>(`/trips/${tripId}/bookings/${kind}`, { method: "DELETE" });

// Changes by hand. They use no AI, so they don't count towards the limits.

/** `number` counts the days from 1, in the order they are shown. */
export const editDay = (tripId: string, number: number, { day: _, ...parts }: Day) =>
  request<{ plan: Plan }>(`/trips/${tripId}/days/${number}`, { method: "PUT", body: parts });

export const chooseOption = (tripId: string, kind: BookingKind, option: number) =>
  request<{ plan: Plan }>(`/trips/${tripId}/choice`, { method: "PUT", body: { kind, option } });

export const savePacking = (tripId: string, items: PackingItem[]) =>
  request<{ packing: PackingItem[] }>(`/trips/${tripId}/packing`, { method: "PUT", body: { items } });

// Going together. Each answers with the whole group as it now is.

type GroupAnswer = { group: Group | null };

/** Starts the group, or replaces its invite link. */
export const makeInvite = (tripId: string, name?: string) =>
  request<GroupAnswer>(`/trips/${tripId}/invite`, { body: { name } });

export const joinTrip = (tripId: string, code: string, name: string) =>
  request<GroupAnswer>(`/trips/${tripId}/members`, { body: { code, name } });

export const removeMember = (tripId: string, memberId: string) =>
  request<GroupAnswer>(`/trips/${tripId}/members/${memberId}`, { method: "DELETE" });

export const vote = (tripId: string, kind: BookingKind, option: number | null) =>
  request<GroupAnswer>(`/trips/${tripId}/votes/${kind}`, { method: "PUT", body: { option } });

export const addExpense = (tripId: string, expense: NewExpense) =>
  request<GroupAnswer>(`/trips/${tripId}/expenses`, { body: expense });

export const deleteExpense = (tripId: string, expenseId: string) =>
  request<GroupAnswer>(`/trips/${tripId}/expenses/${expenseId}`, { method: "DELETE" });

// On the trip.

type PhotosAnswer = { photos: Photo[] };

export const photoUrl = (tripId: string, photoId: string) => `/api/trips/${tripId}/photos/${photoId}`;

export const addPhoto = (tripId: string, photo: Blob) =>
  request<PhotosAnswer>(`/trips/${tripId}/photos`, { body: photo });

export const deletePhoto = (tripId: string, photoId: string) =>
  request<PhotosAnswer>(`/trips/${tripId}/photos/${photoId}`, { method: "DELETE" });

export const getPushKey = () => request<{ key: string }>("/push-key");

/** `subscription` is this browser's address for notifications. */
export const remind = (tripId: string, subscription: PushSubscriptionJSON) =>
  request<{ reminders: boolean }>(`/trips/${tripId}/reminders`, { method: "PUT", body: subscription });

export const stopReminding = (tripId: string) =>
  request<{ reminders: boolean }>(`/trips/${tripId}/reminders`, { method: "DELETE" });
