import { UserRound } from "lucide-react";
import { useEffect, useRef, useState, type CSSProperties, type ReactNode } from "react";

import type { Entry } from "@/lib/activity";
import { AGENTS, RESEARCH, type AgentId } from "@/lib/agents";
import { headline, isRevision, stations, type Agents, type Station } from "@/lib/progress";
import type { Plan } from "@/lib/types";

import { ActivityFeed } from "./ActivityFeed";
import { AgentDetails } from "./AgentDetails";
import { TALL, tallTracks, tallX, tallY, WIDE, wideSpot, wideTracks, type Stop, type Track } from "./agentTracks";
import styles from "./AgentMap.module.css";

const YOU = { name: "You", icon: UserRound, line: "var(--line-trunk)" };

/** Every stop in the order work reaches it, which is also the reading order. */
const STOPS: Stop[] = [
  "memory_agent", "planner_agent", "revision_agent", ...RESEARCH,
  "supervisor_agent", "critic_agent", "you",
];

/**
 * The agents as a metro map, live. Wide screens get the whole network, phones
 * a vertical one with only this round's route. Both draw the same list.
 */
export function AgentMap({ agents, log, plan, reconnecting, focus }: {
  agents: Agents;
  log: Entry[];
  plan: Plan;
  reconnecting: boolean;
  /** Move here, because the user just asked for this work. */
  focus: boolean;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focus) heading.current?.focus();
  }, [focus]);

  const [open, setOpen] = useState<AgentId>();
  const buttons = useRef(new Map<AgentId, HTMLButtonElement | null>());
  const close = () => {
    if (open) buttons.current.get(open)?.focus();
    setOpen(undefined);
  };

  const revising = isRevision(agents);
  const all = stations(agents, plan);
  const at = (stop: Stop): Station =>
    stop === "you" ? { status: "waiting", note: "Your review" } : all[stop];

  const offRoute = revising ? ["memory_agent", "planner_agent"] : ["revision_agent"];
  const route = STOPS.filter((stop) => !offRoute.includes(stop));

  const done = Object.values(all).filter(({ status }) => status === "done").length;
  // Every agent but the revision one takes part in a first plan. How many a
  // change needs is only known at the end.
  const total = Object.keys(AGENTS).length - 1;

  return (
    <section className={styles.panel} aria-labelledby="progress">
      <div className={styles.top}>
        <h2 id="progress" ref={heading} tabIndex={-1}>
          {revising ? "Updating your plan" : "Planning your trip"}
        </h2>
        <p role="status" className={styles.now}>
          {headline(all)} {revising ? `${done} finished.` : `${done} of ${total} finished.`}
        </p>
      </div>

      <div className={styles.map}>
        <Tracks className={styles.wide} box={WIDE} tracks={wideTracks(all, revising)} stretch />
        <Tracks className={styles.tall} box={{ width: TALL.width, height: route.length * TALL.row }}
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
                {stop === "you" ? (
                  <div className={styles.face}>{face}</div>
                ) : (
                  <button
                    type="button"
                    className={styles.face}
                    ref={(node) => {
                      buttons.current.set(stop, node);
                    }}
                    aria-expanded={open === stop}
                    aria-controls="agent-details"
                    onClick={(event) => {
                      if (open === stop) return close();
                      setOpen(stop);
                      // Clear of the sheet that opens over the foot of a phone.
                      event.currentTarget.scrollIntoView?.({ block: "nearest" });
                    }}
                  >
                    {face}
                  </button>
                )}
              </li>
            );
          })}
        </ol>
      </div>

      <div className={styles.more}>
        <div id="agent-details">
          {open ? (
            <AgentDetails
              key={open}
              agent={open}
              station={all[open]}
              log={log}
              plan={plan}
              onClose={close}
            />
          ) : (
            <p className={styles.hint}>
              Choose a station to see what that agent does, what it found and
              how long it took.
            </p>
          )}
        </div>
        <ActivityFeed log={log} />
      </div>

      <p className={styles.hint}>
        This usually takes about a minute. You can leave and come back to this
        address.
      </p>
      {reconnecting && (
        <p role="status" className={styles.reconnecting}>
          Connection lost. Reconnecting; nothing is lost.
        </p>
      )}
    </section>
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
      style={{ "--height": box.height } as CSSProperties}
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
