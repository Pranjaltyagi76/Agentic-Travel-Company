"use client";

import { useEffect, useRef, useState } from "react";

import { useMe } from "@/lib/account";
import { ApiError, loginUrl, retry } from "@/lib/api";
import { limitMessage, tripFacts, tripTitle } from "@/lib/format";
import { steps as stepsOf } from "@/lib/progress";
import { useRun } from "@/lib/useRun";

import { Button } from "./Button";
import buttons from "./Button.module.css";
import { Notice } from "./Notice";
import { PlanBody } from "./PlanBody";
import styles from "./PlanScreen.module.css";
import { Progress } from "./Progress";
import { Review } from "./Review";
import { Sign } from "./Sign";

export function PlanScreen({ id }: { id: string }) {
  const { load, run, agents, reconnecting, reload, refresh, resume } = useRun(id);
  const wasRunning = useRef(false);
  const [announcement, setAnnouncement] = useState("");
  // Set once the user sends the agents back to work from this page.
  const [follow, setFollow] = useState(false);
  const status = run?.status;
  const signinAvailable = useMe()?.signin_available ?? true;

  useEffect(() => {
    if (wasRunning.current && status === "awaiting_review") {
      setAnnouncement("Your plan is ready to review.");
    }
    wasRunning.current = status === "running";
  }, [status]);

  const trip = run?.plan.extracted_requirements;
  const known = tripFacts(trip);
  const title = tripTitle(trip);
  useEffect(() => {
    document.title = `${title} | AI Travel Company`;
  }, [title]);

  if (load === "signed_out") {
    return (
      <Notice
        title="Sign in to see this plan"
        action={
          signinAvailable && (
            <a className={`${buttons.button} ${buttons.primary}`} href={loginUrl(`/plan/${id}`)}>
              Sign in with Google
            </a>
          )
        }
      >
        Plans are private to the person who asked for them. If someone wants
        to show you theirs, they can share a link to it.
      </Notice>
    );
  }
  if (load === "missing") {
    return (
      <Notice title="We can’t find this plan" link>
        Check that you have the whole address. If you do, the plan may have been
        removed.
      </Notice>
    );
  }
  if (load === "unreachable") {
    return (
      <Notice
        title="We couldn’t load this plan"
        action={<Button onClick={reload}>Try again</Button>}
      >
        Check your connection and try again. Your plan is safe.
      </Notice>
    );
  }
  if (!run) {
    return (
      <p role="status" className={styles.loading}>
        Loading your plan…
      </p>
    );
  }

  const { plan } = run;
  const running = status === "running";

  const resumeAndShow = (revising: boolean) => {
    setFollow(true);
    resume(revising);
  };

  /** Whether an agent's part of the plan is still to come. */
  const stateOf = (...names: string[]) => {
    if (!running) return "settled";
    if ("revision_agent" in agents) {
      return names.some((name) => agents[name] === "started") ? "updating" : "settled";
    }
    return names.every((name) => agents[name] === "completed") ? "settled" : "waiting";
  };

  const aside = (
    <aside key="aside">
      <div className={styles.sticky}>
        {running && (
          <Progress steps={stepsOf(agents, plan)} reconnecting={reconnecting} focus={follow} />
        )}
        {status === "failed" && (
          <Failed id={id} message={run.error} onResume={() => resumeAndShow(false)} onRefresh={refresh} />
        )}
        {(status === "awaiting_review" || status === "approved") && (
          <Review run={run} title={title} onRefresh={refresh} onResume={() => resumeAndShow(true)} />
        )}
      </div>
    </aside>
  );

  const finished = status === "awaiting_review" || status === "approved";
  const parts = (
    <PlanBody
      key="plan"
      plan={plan}
      stateOf={stateOf}
      running={running}
      mapSource={finished ? `/runs/${id}` : undefined}
    />
  );

  return (
    <>
      <Sign title={title}>
        {known.length ? (
          <ul className={styles.facts} aria-label="What we understood">
            {known.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        ) : (
          !trip && <p className={styles.query}>{run.query}</p>
        )}
      </Sign>

      <p role="status" className="sr-only">
        {announcement}
      </p>

      {status === "awaiting_review" && (
        <p className={styles.ready}>
          Your plan is ready. Read it through, then{" "}
          <a href="#review">approve it or ask for changes</a>.
        </p>
      )}

      <div className={styles.columns}>
        {/* On a phone, progress comes before the plan and the review after. */}
        {running ? [aside, parts] : [parts, aside]}
      </div>
    </>
  );
}

function Failed({ id, message, onResume, onRefresh }: {
  id: string;
  message: string;
  onResume: () => void;
  onRefresh: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function tryAgain() {
    setBusy(true);
    setError("");
    try {
      await retry(id);
      onResume();
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 409) await onRefresh();
      else if (problem instanceof ApiError && problem.status === 429)
        setError(limitMessage(problem.limit, problem.resetsAt));
      else setError("We couldn’t reach the planner. Check your connection.");
      setBusy(false);
    }
  }

  return (
    <section className={styles.failed} aria-labelledby="failed">
      <h2 id="failed">Planning stopped</h2>
      <p role="alert">{message}</p>
      <p>Trying again continues from where it stopped.</p>
      <Button busy={busy && "Starting again…"} onClick={tryAgain}>
        Try again
      </Button>
      {error && <p role="alert">{error}</p>}
    </section>
  );
}
