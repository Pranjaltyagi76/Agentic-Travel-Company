import { X } from "lucide-react";
import { useEffect, useRef } from "react";

import { duration, sourceOf, timingOf, type Entry } from "@/lib/activity";
import { AGENTS, sourceName, type AgentId } from "@/lib/agents";
import { tripFacts } from "@/lib/format";
import type { Station } from "@/lib/progress";
import type { Plan } from "@/lib/types";

import styles from "./AgentDetails.module.css";
import { LineIcon } from "./LineIcon";

/** One agent up close: beside the feed, or in a sheet over the foot of a phone. */
export function AgentDetails({ agent, station, log, plan, onClose }: {
  agent: AgentId;
  station: Station;
  log: Entry[];
  plan: Plan;
  onClose: () => void;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => heading.current?.focus(), []);

  const look = AGENTS[agent];
  const { status, note } = station;
  const more = status === "done" ? moreFrom(agent, plan) : [];

  return (
    <section
      className={styles.details}
      aria-labelledby="agent-title"
      onKeyDown={(event) => {
        if (event.key === "Escape") onClose();
      }}
    >
      <div className={styles.top}>
        <LineIcon look={look} />
        <h3 id="agent-title" ref={heading} tabIndex={-1}>
          {look.name} agent
        </h3>
        <button type="button" className={styles.close} onClick={onClose} aria-label="Close">
          <X size={20} aria-hidden="true" />
        </button>
      </div>
      <dl>
        <div>
          <dt>Task</dt>
          <dd>{look.task}</dd>
        </div>
        <div>
          <dt>{status === "done" ? "Result" : "Status"}</dt>
          <dd>
            {note}
            {!!more.length && (
              <ul>
                {more.map((line) => (
                  <li key={line}>{line}</li>
                ))}
              </ul>
            )}
          </dd>
        </div>
        <div>
          <dt>Source</dt>
          <dd>{"basis" in look ? look.basis : status === "done" ? sourceName(sourceOf(log, agent)) : "Known once it finishes"}</dd>
        </div>
        <div>
          <dt>Time</dt>
          <dd>{timeOf(agent, status, log)}</dd>
        </div>
      </dl>
    </section>
  );
}

/** The rest of a result, for agents whose work has no section in the plan. */
function moreFrom(agent: AgentId, plan: Plan): string[] {
  if (agent === "planner_agent") return tripFacts(plan.extracted_requirements);
  if (agent === "supervisor_agent") return plan.supervisor_report?.remarks ?? [];
  return [];
}

function timeOf(agent: AgentId, status: Station["status"], log: Entry[]) {
  if (status === "idle" || status === "waiting") return "Not started";
  const { after, took } = timingOf(log, agent);
  if (status === "done") return took === undefined ? "Not recorded" : duration(took);
  return after === undefined ? "Working now" : `Working now. Started ${duration(after)} in.`;
}
