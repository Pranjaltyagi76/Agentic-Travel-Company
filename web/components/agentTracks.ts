// Where the stops and lines of the agent map go. Lengths are in sixteenths of
// a rem, so the map grows with the reader's text size.

import { AGENTS, RESEARCH, type AgentId } from "@/lib/agents";
import type { Stations } from "@/lib/progress";

export type Stop = AgentId | "you";

export type Track = {
  id: string;
  d: string;
  line: string;
  /** Nothing on it yet, work on its way, or work been through. */
  state: "quiet" | "busy" | "travelled";
};

const TRUNK = "var(--line-trunk)";
const MIDDLE_LANE = (RESEARCH.length - 1) / 2;

const researchIndex = (stop: Stop) => (RESEARCH as readonly Stop[]).indexOf(stop);

/** The line that brings work to an agent. */
const into = (all: Stations, id: AgentId): Track["state"] =>
  ({ idle: "quiet", waiting: "quiet", working: "busy", done: "travelled" } as const)[all[id].status];

/** The line that takes its results onwards. */
const outOf = (all: Stations, id: AgentId): Track["state"] =>
  all[id].status === "done" ? "travelled" : "quiet";

// ── Wide: left to right. The width stretches to fit; the height doesn't. ──

export const WIDE = { width: 1000, height: 440 };

const GAP = 54;
const MIDDLE = 188;
const LOOP = 412;
const X = { memory: 45, planner: 135, split: 185, sign: 475, join: 767, supervisor: 805, critic: 885, you: 960 };
/** Neighbouring lines turn off this far apart, so they run side by side. */
const STAGGER = 14;

/** Centre of a stop. Agents on their own line get a sign across it. */
export function wideSpot(stop: Stop): { x: number; y: number; sign: boolean } {
  switch (stop) {
    case "memory_agent":
      return { x: X.memory, y: MIDDLE, sign: false };
    case "planner_agent":
      return { x: X.planner, y: MIDDLE, sign: false };
    case "supervisor_agent":
      return { x: X.supervisor, y: MIDDLE, sign: false };
    case "critic_agent":
      return { x: X.critic, y: MIDDLE, sign: false };
    case "you":
      return { x: X.you, y: MIDDLE, sign: false };
    case "revision_agent":
      return { x: X.sign, y: LOOP, sign: true };
    default:
      return { x: X.sign, y: MIDDLE + (researchIndex(stop) - MIDDLE_LANE) * GAP, sign: true };
  }
}

export function wideTracks(all: Stations, revising: boolean): Track[] {
  const flat = (id: string, from: number, to: number, state: Track["state"]): Track => ({
    id, d: `M${from} ${MIDDLE}H${to}`, line: TRUNK, state,
  });
  const loop = into(all, "revision_agent");

  return [
    flat("planner", X.memory, X.planner, into(all, "planner_agent")),
    flat("split", X.planner, X.split, outOf(all, "planner_agent")),
    // A change goes back past the planner, straight to the agents it affects.
    {
      id: "loop",
      d: `M${X.you} ${MIDDLE}V${LOOP - 20}l-20 20H${X.split + 20}l-20 -20V${MIDDLE}`,
      line: TRUNK,
      state: revising ? loop : "quiet",
    },
    ...RESEARCH.flatMap((agent, index): Track[] => {
      const rise = (index - MIDDLE_LANE) * GAP;
      const run = Math.abs(rise);
      const wait = (MIDDLE_LANE - Math.abs(index - MIDDLE_LANE)) * STAGGER;
      const { line } = AGENTS[agent];
      return [
        {
          id: `${agent}-in`,
          d: `M${X.split} ${MIDDLE}h${wait}l${run} ${rise}H${X.sign}`,
          line,
          state: into(all, agent),
        },
        {
          id: `${agent}-out`,
          d: `M${X.sign} ${MIDDLE + rise}H${X.join - wait - run}l${run} ${-rise}H${X.join}`,
          line,
          state: outOf(all, agent),
        },
      ];
    }),
    flat("supervisor", X.join, X.supervisor, into(all, "supervisor_agent")),
    flat("critic", X.supervisor, X.critic, into(all, "critic_agent")),
    flat("you", X.critic, X.you, outOf(all, "critic_agent")),
  ];
}

// ── Tall: top to bottom, one row a stop and one lane an agent. ──

export const TALL = { width: 76, row: 52 };
/** With room for the loop a change takes, beside the lanes. */
const LOOP_WIDTH = 90;
const LOOP_LANE = 82;

export const tallWidth = (route: Stop[]) =>
  route.includes("revision_agent") ? LOOP_WIDTH : TALL.width;

const LANE = 10;
const EDGE = 8;
/** How far from a trunk stop the lines split and join. */
const CLEAR = 8;

export const tallX = (stop: Stop) => {
  const index = researchIndex(stop);
  return EDGE + (index < 0 ? MIDDLE_LANE : index) * LANE;
};

export const tallY = (row: number) => (row + 0.5) * TALL.row;

export function tallTracks(route: Stop[], all: Stations): Track[] {
  const trunk = tallX("you");
  const y = (stop: Stop) => tallY(route.indexOf(stop));
  const split = y(RESEARCH[0]) - TALL.row + CLEAR;
  const join = y("supervisor_agent") - CLEAR;
  const down = (id: string, from: number, to: number, state: Track["state"]): Track => ({
    id, d: `M${trunk} ${from}V${to}`, line: TRUNK, state,
  });

  return [
    ...(route.includes("planner_agent")
      ? [down("planner", y("memory_agent"), y("planner_agent"), into(all, "planner_agent"))]
      : []),
    // From your review back up to the start.
    ...(route.includes("revision_agent")
      ? [{
          id: "loop",
          d: `M${trunk} ${y("you")}H${LOOP_LANE - 10}l10 -10V${y("revision_agent") + 10}l-10 -10H${trunk}`,
          line: TRUNK,
          state: into(all, "revision_agent"),
        }]
      : []),
    ...RESEARCH.flatMap((agent): Track[] => {
      const x = tallX(agent);
      const run = Math.abs(x - trunk);
      const { line } = AGENTS[agent];
      return [
        {
          id: `${agent}-in`,
          d: `M${trunk} ${split}L${x} ${split + run}V${y(agent)}`,
          line,
          state: into(all, agent),
        },
        {
          id: `${agent}-out`,
          d: `M${x} ${y(agent)}V${join - run}L${trunk} ${join}`,
          line,
          state: outOf(all, agent),
        },
      ];
    }),
    down("supervisor", join, y("supervisor_agent"), into(all, "supervisor_agent")),
    down("critic", y("supervisor_agent"), y("critic_agent"), into(all, "critic_agent")),
    down("you", y("critic_agent"), y("you"), outOf(all, "critic_agent")),
  ];
}
