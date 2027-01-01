"use client";

import { useCallback, useEffect, useReducer, useRef } from "react";

import { addEntry, type Entry } from "./activity";
import { ApiError, getRun, streamUrl } from "./api";
import { applyEvent, type Agents } from "./progress";
import type { AgentEvent, Run } from "./types";

const RECONNECT_MS = 3000;

type State = {
  load: "loading" | "ready" | "missing" | "signed_out" | "unreachable";
  run?: Run;
  agents: Agents;
  /** What the agents did in this round, oldest first. */
  log: Entry[];
  reconnecting: boolean;
  /** How many plans wait before this one; nothing once it has started. */
  ahead?: number;
};

type Action =
  | { type: "loading" }
  | { type: "loaded"; run: Run }
  | { type: "load_failed"; load: "missing" | "signed_out" | "unreachable" }
  | { type: "agent"; event: AgentEvent }
  | { type: "resumed"; revising: boolean }
  | { type: "queue"; ahead?: number }
  | { type: "connection"; lost: boolean };

export function reducer(state: State, action: Action): State {
  switch (action.type) {
    case "loading":
      return { ...state, load: "loading" };
    case "loaded":
      return { ...state, load: "ready", run: action.run, reconnecting: false };
    case "load_failed":
      return { ...state, load: action.load };
    case "agent": {
      if (!state.run) return state;
      const plan = { ...state.run.plan, ...action.event.data };
      return {
        ...state,
        ahead: undefined,
        agents: applyEvent(state.agents, action.event),
        log: addEntry(state.log, action.event, plan),
        run: { ...state.run, plan },
      };
    }
    case "resumed":
      if (!state.run) return state;
      return {
        ...state,
        run: { ...state.run, status: "running", error: "" },
        // Show the new round at once, not the finished one until news arrives.
        agents: action.revising ? { revision_agent: "started" } : state.agents,
        log: action.revising ? [] : state.log,
      };
    case "queue":
      return { ...state, ahead: action.ahead };
    case "connection":
      return { ...state, reconnecting: action.lost };
  }
}

/** Loads a run and, while the agents work on it, follows them live. */
export function useRun(id: string) {
  const [state, dispatch] = useReducer(reducer, {
    load: "loading",
    agents: {},
    log: [],
    reconnecting: false,
  });
  const lastEvent = useRef(0);

  const load = useCallback(async () => {
    try {
      const run = await getRun(id);
      dispatch({ type: "loaded", run });
      return run;
    } catch (error) {
      const status = error instanceof ApiError ? error.status : 0;
      dispatch({
        type: "load_failed",
        // 422 means the id in the address isn't one we could have made.
        load: [404, 422].includes(status) ? "missing" : status === 401 ? "signed_out" : "unreachable",
      });
      return undefined;
    }
  }, [id]);

  useEffect(() => {
    void load();
  }, [load]);

  const running = state.run?.status === "running";

  useEffect(() => {
    if (!running) return;
    let source: EventSource;
    let timer: ReturnType<typeof setTimeout>;
    let left = false;

    const connect = () => {
      source = new EventSource(streamUrl(id, lastEvent.current));
      source.onopen = () => dispatch({ type: "connection", lost: false });
      source.addEventListener("agent", (message) => {
        lastEvent.current = Number(message.lastEventId);
        dispatch({ type: "agent", event: JSON.parse(message.data) });
      });
      source.addEventListener("queue", (message) => {
        dispatch({ type: "queue", ahead: JSON.parse(message.data).ahead ?? undefined });
      });
      source.addEventListener("end", () => {
        source.close();
        void load().then((run) => {
          // Someone may have asked for changes in another tab meanwhile.
          if (run?.status === "running" && !left) connect();
        });
      });
      source.onerror = () => {
        dispatch({ type: "connection", lost: true });
        // The browser reconnects by itself unless the server refused.
        if (source.readyState === EventSource.CLOSED) {
          timer = setTimeout(connect, RECONNECT_MS);
        }
      };
    };

    connect();
    return () => {
      left = true;
      source.close();
      clearTimeout(timer);
    };
  }, [id, running, load]);

  return {
    ...state,
    /** Load again after the first load failed. */
    reload: () => {
      dispatch({ type: "loading" });
      void load();
    },
    /** Fetch the latest state, for example after another tab changed it. */
    refresh: load,
    /** The same, but if it fails what is shown still stands. */
    look: () => getRun(id).then((run) => dispatch({ type: "loaded", run }), () => {}),
    /** The agents are working again, on changes or after a failure. */
    resume: (revising: boolean) => dispatch({ type: "resumed", revising }),
  };
}
