import { UserRound } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";

import { AGENTS, RESEARCH, type AgentId } from "@/lib/agents";
import type { Station, Stations } from "@/lib/progress";

import { TALL, tallTracks, tallWidth, tallX, tallY, WIDE, wideSpot, wideTracks, type Stop, type Track } from "./agentTracks";
import styles from "./MetroMap.module.css";

const YOU = { name: "You", icon: UserRound, line: "var(--line-trunk)" };

/** Every stop in the order work reaches it, which is also the reading order. */
const STOPS: Stop[] = [
  "memory_agent", "planner_agent", "revision_agent", ...RESEARCH,
  "supervisor_agent", "critic_agent", "you",
];

/**
 * The agents as a metro map. Wide screens get the whole network, phones a
 * vertical one with only the stops on the route. Both draw the same list.
 */
export function MetroMap({ all, you, revising, offRoute, renderFace }: {
  all: Stations;
  you: Station;
  /** Whether work is on its way back around the loop. */
  revising: boolean;
  /** Agents to leave out of the vertical map. */
  offRoute: Stop[];
  /** Wraps an agent's icon and words, to make them do something. */
  renderFace?: (agent: AgentId, className: string, face: ReactNode) => ReactNode;
}) {
  const at = (stop: Stop) => (stop === "you" ? you : all[stop]);
  const route = STOPS.filter((stop) => !offRoute.includes(stop));

  return (
    <div className={styles.map}>
      <Tracks className={styles.wide} box={WIDE} tracks={wideTracks(all, revising)} stretch />
      <Tracks className={styles.tall} box={{ width: tallWidth(route), height: route.length * TALL.row }}
        tracks={tallTracks(route, all)}>
        {route.map((stop, row) => (
          <circle
            key={stop}
            className={`${styles.dot} ${styles[at(stop).status]}`}
            style={lineOf(stop)}
            cx={tallX(stop)}
            cy={tallY(row)}
            r={5.5}
          />
        ))}
      </Tracks>
      <ol className={styles.stops}>
        {STOPS.map((stop) => {
          const { name, icon: Icon } = stop === "you" ? YOU : AGENTS[stop];
          const { status, note } = at(stop);
          const { x, y, sign } = wideSpot(stop);
          const face = (
            <>
              <span className={styles.mark} aria-hidden="true">
                <Icon size={18} strokeWidth={2.25} />
              </span>
              <span className={styles.words}>
                <span className={styles.name}>{name}</span>{" "}
                <span className={styles.note}>{note}</span>
              </span>
            </>
          );
          return (
            <li
              key={stop}
              className={[
                styles.stop,
                styles[status],
                sign ? styles.sign : styles.trunk,
                !route.includes(stop) && styles.offRoute,
              ].filter(Boolean).join(" ")}
              style={{ ...lineOf(stop), "--x": x / WIDE.width, "--y": y } as CSSProperties}
            >
              {stop !== "you" && renderFace
                ? renderFace(stop, styles.face, face)
                : <div className={styles.face}>{face}</div>}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

const lineOf = (stop: Stop) =>
  ({ "--agent": stop === "you" ? YOU.line : AGENTS[stop as AgentId].line }) as CSSProperties;

function Tracks({ className, box, tracks, stretch = false, children }: {
  className: string;
  box: { width: number; height: number };
  tracks: Track[];
  stretch?: boolean;
  children?: ReactNode;
}) {
  return (
    <svg
      className={className}
      viewBox={`0 0 ${box.width} ${box.height}`}
      style={{ "--width": box.width, "--height": box.height } as CSSProperties}
      preserveAspectRatio={stretch ? "none" : undefined}
      aria-hidden="true"
    >
      {tracks.map(({ id, d }) => (
        <path key={id} className={styles.bed} d={d} />
      ))}
      {/* Over the bed, so a quiet line never crosses a busy one. */}
      {tracks.map(({ id, d, line, state }) =>
        state === "quiet" ? null : (
          <path key={id} className={styles[state]} d={d} style={{ "--agent": line } as CSSProperties} />
        ),
      )}
      {children}
    </svg>
  );
}
