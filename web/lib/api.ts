import { accountId } from "./account";
import type { MapData, Plan, Run, RunStatus, SavedTrip } from "./types";

/** The server answered, but refused. `status` is the HTTP status code. */
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`Request failed with status ${status}`);
  }
}

type Options = { method?: "POST" | "DELETE"; body?: unknown; account?: boolean };

async function request<T>(path: string, options: Options = {}): Promise<T> {
  const { body, account } = options;
  const method = options.method ?? (body !== undefined ? "POST" : "GET");
  const response = await fetch(`/api${path}`, {
    cache: "no-store",
    method,
    headers: {
      ...(body !== undefined && { "Content-Type": "application/json" }),
      ...(account && { "X-Account-Id": accountId() }),
    },
    ...(body !== undefined && { body: JSON.stringify(body) }),
  });
  if (!response.ok) throw new ApiError(response.status);
  return response.status === 204 ? (undefined as T) : response.json();
}

type Status = { run_id: string; status: RunStatus };

export const createRun = (query: string) =>
  request<Status>("/runs", { body: { query } });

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

/** A plan's own address in the API: a run, or a saved trip. */
export type PlanSource = `/runs/${string}` | `/trips/${string}`;

export const getMap = (source: PlanSource) => request<MapData>(`${source}/map`);

export const pdfUrl = (source: PlanSource) => `/api${source}/pdf`;

export const saveTrip = (runId: string) =>
  request<{ trip_id: string }>("/trips", { body: { run_id: runId }, account: true });

export const listTrips = () => request<SavedTrip[]>("/trips", { account: true });

export const deleteTrip = (id: string) =>
  request<void>(`/trips/${id}`, { method: "DELETE", account: true });

export const getTrip = (id: string) =>
  request<{ trip_id: string; plan: Plan }>(`/trips/${id}`);
