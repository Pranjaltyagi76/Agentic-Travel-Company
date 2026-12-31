import { useEffect, useRef, useState } from "react";

import type { Entry } from "@/lib/activity";
import { AGENTS, type AgentId } from "@/lib/agents";
import { headline, isRevision, stations, type Agents } from "@/lib/progress";
import type { Plan } from "@/lib/types";

import { ActivityFeed } from "./ActivityFeed";
import { AgentDetails } from "./AgentDetails";
import styles from "./AgentMap.module.css";
import { MetroMap } from "./MetroMap";

/** The agents at work on this plan, live, with what each one did. */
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

      <MetroMap
        all={all}
        you={{ status: "waiting", note: "Your review" }}
        revising={revising}
        offRoute={revising ? ["memory_agent", "planner_agent"] : ["revision_agent"]}
        renderFace={(stop, className, face) => (
          <button
            type="button"
            className={className}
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
      />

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
