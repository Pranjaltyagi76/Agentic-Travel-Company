import { useRef, useState } from "react";

import type { Entry } from "@/lib/activity";
import type { AgentId } from "@/lib/agents";
import type { Station, Stations } from "@/lib/progress";
import type { Plan } from "@/lib/types";

import { ActivityFeed } from "./ActivityFeed";
import styles from "./AgentBoard.module.css";
import { AgentDetails } from "./AgentDetails";
import { MetroMap } from "./MetroMap";

/** One round of work: the map, any agent up close, and what happened. */
export function AgentBoard({ all, you, revising, log, plan }: {
  all: Stations;
  you: Station;
  revising: boolean;
  log: Entry[];
  plan: Plan;
}) {
  const [open, setOpen] = useState<AgentId>();
  const buttons = useRef(new Map<AgentId, HTMLButtonElement | null>());
  const close = () => {
    if (open) buttons.current.get(open)?.focus();
    setOpen(undefined);
  };

  return (
    <>
      <MetroMap
        all={all}
        you={you}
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
    </>
  );
}

/** What they asked to change, in their own words. */
export const Asked = ({ children }: { children: string }) => (
  <p className={styles.asked}>
    <span>You asked:</span> {children}
  </p>
);
