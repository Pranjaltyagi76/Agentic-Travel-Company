import type { CSSProperties } from "react";

import { clock, feed, type Entry } from "@/lib/activity";
import { AGENTS } from "@/lib/agents";

import styles from "./ActivityFeed.module.css";

/** Everything the agents have done in this round, newest first. */
export function ActivityFeed({ log }: { log: Entry[] }) {
  const items = feed(log);
  return (
    <section className={styles.feed} aria-labelledby="activity">
      <h3 id="activity">Activity</h3>
      {items.length ? (
        // Focusable so the keyboard can scroll it.
        <ol tabIndex={0} aria-labelledby="activity">
          {items.map(({ key, agents, text, detail, after }) => (
            <li key={key} style={{ "--agent": dot(agents) } as CSSProperties}>
              <span className={styles.time}>{after === undefined ? "" : clock(after)}</span>
              <div>
                <p>{text}</p>
                {detail && <p className={styles.detail}>{detail}</p>}
              </div>
            </li>
          ))}
        </ol>
      ) : (
        <p className={styles.detail}>Nothing yet.</p>
      )}
    </section>
  );
}

const dot = (agents: (keyof typeof AGENTS)[]) =>
  agents.length === 1 ? AGENTS[agents[0]].line : "var(--line-trunk)";
