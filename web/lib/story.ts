import { addEntry, type Entry } from "./activity";
import { applyEvent, type Agents } from "./progress";
import type { AgentEvent, Plan } from "./types";

/** The first plan, or one change to it. */
export type Round = {
  events: AgentEvent[];
  /** The plan as it was when this round started. */
  before: Plan;
  /** What they asked to change; not for the first plan. */
  asked?: string;
};

const starts = ({ agent, status }: AgentEvent) => agent === "revision_agent" && status === "started";

/** Split everything the agents did into rounds. */
export function toRounds(events: AgentEvent[]): Round[] {
  const rounds: Round[] = [];
  let plan: Plan = {};
  for (const event of events) {
    const last = rounds.at(-1);
    if (!last || starts(event)) {
      // A change that was cut off runs again from the start: tell it once.
      if (last && starts(last.events[0]) && !last.events.some(
        ({ agent, status }) => agent === "revision_agent" && status === "completed",
      )) rounds.pop();
      rounds.push({ events: [event], before: plan });
    } else {
      last.events.push(event);
    }
    plan = { ...plan, ...event.data };
  }
  return rounds.map((round) =>
    starts(round.events[0])
      ? { ...round, asked: round.events.findLast(({ data }) => data?.revision_history)?.data?.revision_history?.at(-1)?.comments }
      : round,
  );
}

/** How things stood after the first `position` events of a round. */
export function momentOf({ events, before }: Round, position: number) {
  return events.slice(0, position).reduce<{ agents: Agents; log: Entry[]; plan: Plan }>(
    ({ agents, log, plan }, event) => {
      const next = { ...plan, ...event.data };
      return { agents: applyEvent(agents, event), log: addEntry(log, event, next), plan: next };
    },
    { agents: {}, log: [], plan: before },
  );
}

/** Seconds from the first to the last event, if we know. */
export function lengthOf({ events }: Round) {
  const from = events[0]?.at;
  const to = events.findLast(({ at }) => at !== undefined)?.at;
  return from === undefined || to === undefined || to <= from ? undefined : to - from;
}

/** How the replay's speed compares with what really happened. */
export function speedNote(round: Round): string {
  const took = lengthOf(round);
  if (took === undefined) return "The replay runs at an even pace, because we don’t have the real times.";
  const plays = pacing(round).reduce((sum, wait) => sum + wait, 0) / 1000;
  const speed =
    plays < took * 0.9 ? "The replay is sped up"
    : plays > took * 1.1 ? "The replay is slowed down so you can follow it"
    : "The replay runs at about the real speed";
  return `${speed}; the times in the activity are the real ones.`;
}

const PLAY_MS = 14_000;
const SHORTEST_MS = 90;
const LONGEST_MS = 1800;
const UNKNOWN_MS = 500;

/**
 * How long to wait before showing each event: in proportion to the real time,
 * squeezed into about fifteen seconds, with long waits cut short.
 */
export function pacing({ events }: Round): number[] {
  const gaps = events.map(({ at }, index) => {
    const previous = events[index - 1]?.at;
    return index === 0 ? 0 : at === undefined || previous === undefined ? undefined : Math.max(0, at - previous);
  });
  const total = gaps.reduce<number>((sum, gap) => sum + Math.min(gap ?? 0, 20), 0);
  return gaps.map((gap) =>
    gap === undefined || !total
      ? UNKNOWN_MS
      : Math.min(LONGEST_MS, Math.max(SHORTEST_MS, (gap / total) * PLAY_MS)),
  );
}
