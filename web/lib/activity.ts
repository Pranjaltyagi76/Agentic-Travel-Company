import { AGENTS, RESEARCH, type AgentId } from "./agents";
import { resultOf } from "./progress";
import type { AgentEvent, Plan } from "./types";

/** One thing an agent did in this round of work. */
export type Entry = {
  agent: AgentId;
  status: AgentEvent["status"];
  /** Seconds since 1970; missing if the server didn't see it happen. */
  at?: number;
  source?: string;
  /** What it had found by then, in a few words. */
  result?: string;
};

/** Add an event to the log. A change starts a new log, as it does the map. */
export function addEntry(log: Entry[], event: AgentEvent, plan: Plan): Entry[] {
  if (!(event.agent in AGENTS)) return log;
  const agent = event.agent as AgentId;
  const { status, at, source } = event;
  const before = status === "started" && agent === "revision_agent" ? [] : log;
  // After a cut-off the server may repeat that an agent finished.
  if (status === "completed" && before.findLast((e) => e.agent === agent)?.status === "completed") {
    return before;
  }
  const result = status === "completed" ? resultOf(agent, plan) : undefined;
  return [...before, { agent, status, at, source, result }];
}

export type Timing = {
  /** Seconds from the start of this round until the agent started. */
  after?: number;
  /** Seconds it worked, once it has finished. */
  took?: number;
};

export function timingOf(log: Entry[], agent: AgentId): Timing {
  const from = log.findLastIndex((entry) => entry.agent === agent && entry.status === "started");
  const end = log.slice(from + 1).find((entry) =>
    // The revision agent runs the others itself; its own part is over by then.
    agent === "revision_agent" ? entry.agent !== agent : entry.agent === agent,
  );
  const start = log[from]?.at;
  return { after: between(log[0]?.at, start), took: between(start, end?.at) };
}

const between = (from?: number, to?: number) =>
  from === undefined || to === undefined ? undefined : Math.max(0, to - from);

export const sourceOf = (log: Entry[], agent: AgentId) =>
  log.findLast((entry) => entry.agent === agent && entry.status === "completed")?.source;

/** "3.4 seconds", "12 seconds", "1 min 5 sec" */
export function duration(seconds: number) {
  if (seconds < 9.95) return `${seconds.toFixed(1)} seconds`;
  const whole = Math.round(seconds);
  return whole < 60 ? `${whole} seconds` : `${Math.floor(whole / 60)} min ${whole % 60} sec`;
}

/** A stopwatch reading: "0:07" */
export const clock = (seconds: number) =>
  `${Math.floor(seconds / 60)}:${String(Math.floor(seconds % 60)).padStart(2, "0")}`;

export type FeedItem = {
  key: string;
  agents: AgentId[];
  text: string;
  detail?: string;
  /** Seconds since this round started. */
  after?: number;
};

const names = new Intl.ListFormat("en-IN", { type: "conjunction" });

/** The log in words, newest first. Agents that set off together share a line. */
export function feed(log: Entry[]): FeedItem[] {
  const items: FeedItem[] = [];
  log.forEach((entry, index) => {
    const { agent, status, at, result } = entry;
    const { name } = AGENTS[agent];
    const after = between(log[0].at, at);
    const last = items.at(-1);
    if (status === "completed") {
      const { took } = timingOf(log.slice(0, index + 1), agent);
      const revision = agent === "revision_agent";
      items.push({
        key: String(index),
        agents: [agent],
        text: revision ? "All your changes are made" : `${name} finished`,
        detail: revision
          ? undefined
          : [result, took !== undefined && duration(took)].filter(Boolean).join(" · "),
        after,
      });
    } else if (
      log[index - 1]?.status === "started" && last &&
      [agent, ...last.agents].every((id) => (RESEARCH as readonly AgentId[]).includes(id))
    ) {
      last.agents = [...last.agents, agent];
      last.text = `${names.format(last.agents.map((id) => AGENTS[id].name))} started side by side`;
    } else {
      items.push({ key: String(index), agents: [agent], text: `${name} started`, after });
    }
  });
  return items.reverse();
}
