import { useEffect, useRef } from "react";

import type { Step } from "@/lib/progress";

import styles from "./Progress.module.css";

const WORDS = { waiting: "Waiting", working: "Working on it", done: "Done" };

/** What each part of the research is doing right now. */
export function Progress({ steps, reconnecting, focus }: {
  steps: Step[];
  reconnecting: boolean;
  /** Move here, because the user just asked for this work. */
  focus: boolean;
}) {
  const heading = useRef<HTMLHeadingElement>(null);
  useEffect(() => {
    if (focus) heading.current?.focus();
  }, [focus]);

  const done = steps.filter((step) => step.status === "done").length;

  return (
    <section className={styles.panel} aria-labelledby="progress">
      <h2 id="progress" ref={heading} tabIndex={-1}>
        {steps[0]?.id === "changes" ? "Updating your plan" : "Planning your trip"}
      </h2>
      <p>
        This usually takes about a minute. You can leave and come back to this
        address.
      </p>
      <p role="status" className="sr-only">
        {done} of {steps.length} steps done
      </p>
      <ol className={styles.steps}>
        {steps.map((step) => (
          <li key={step.id} className={styles[step.status]}>
            <span className={styles.mark} aria-hidden="true">
              {step.status === "done" && (
                <svg viewBox="0 0 16 16">
                  <path d="M3 8.5l3.2 3.2L13 4.8" />
                </svg>
              )}
            </span>
            <span className={styles.label}>{step.label}</span>
            <span className={styles.result}>{step.result ?? WORDS[step.status]}</span>
          </li>
        ))}
      </ol>
      {reconnecting && (
        <p role="status" className={styles.reconnecting}>
          Connection lost. Reconnecting; nothing is lost.
        </p>
      )}
    </section>
  );
}
