import type { Run, RunStatus } from "./types";

/** The server answered, but refused. `status` is the HTTP status code. */
export class ApiError extends Error {
  constructor(readonly status: number) {
    super(`Request failed with status ${status}`);
  }
}

async function request<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api${path}`, {
    cache: "no-store",
    ...(body !== undefined && {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  });
  if (!response.ok) throw new ApiError(response.status);
  return response.json();
}

type Status = { run_id: string; status: RunStatus };

export const createRun = (query: string) =>
  request<Status>("/runs", { query });

export const getRun = (id: string) => request<Run>(`/runs/${id}`);

export const approve = (id: string) =>
  request<Status>(`/runs/${id}/decision`, { decision: "approve" });

export const requestChanges = (id: string, comments: string) =>
  request<Status>(`/runs/${id}/decision`, { decision: "revise", comments });

export const retry = (id: string) => request<Status>(`/runs/${id}/retry`, {});

export const streamUrl = (id: string, after: number) =>
  `/api/runs/${id}/stream?after=${after}`;
