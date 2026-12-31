import { useEffect, useRef } from "react";

import type { Entry } from "@/lib/activity";
import { AGENTS } from "@/lib/agents";
import { headline, isRevision, stations, type Agents } from "@/lib/progress";
import type { Plan } from "@/lib/types";

import { AgentBoard, Asked } from "./AgentBoard";
import styles from "./AgentMap.module.css";

/** The agents at work on this plan, live, with what each one did. */
export function AgentMap({ agents, log, plan, asked, reconnecting, focus }: {
  agents: Agents;
  log: Entry[];
  plan: Plan;
  /** The change they asked for, if we know its words. */
  asked?: string;
  reconnecting: boolean;
  /** Move here, because the user just asked for this work. */
  focus: boolean;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focus) heading.current?.focus();
  }, [focus]);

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

      {revising && asked && <Asked>{asked}</Asked>}

      <AgentBoard
        all={all}
        you={{
          status: "waiting",
          note: all.revision_agent.status === "working" ? "Asked for a change" : "Your review",
        }}
        revising={revising}
        log={log}
        plan={plan}
      />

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
