"use client";

import { useEffect, useRef, useState } from "react";

import { useMe } from "@/lib/account";
import { ApiError, loginUrl, retry, saveTrip } from "@/lib/api";
import { limitMessage, tripFacts, tripTitle } from "@/lib/format";
import { useComingBack } from "@/lib/useComingBack";
import { useRun } from "@/lib/useRun";

import { AgentMap } from "./AgentMap";
import { Button } from "./Button";
import buttons from "./Button.module.css";
import { Notice } from "./Notice";
import { PlanBody } from "./PlanBody";
import styles from "./PlanScreen.module.css";
import { PlanStory } from "./PlanStory";
import { Review } from "./Review";
import { Sign } from "./Sign";
import { PlanSkeleton } from "./Skeleton";

export function PlanScreen({ id }: { id: string }) {
  const { load, run, agents, log, reconnecting, ahead, reload, refresh, look, resume } = useRun(id);
  const wasRunning = useRef(false);
  const [announcement, setAnnouncement] = useState("");
  // Set once the user sends the agents back to work from this page.
  const [follow, setFollow] = useState(false);
  const [asked, setAsked] = useState<string>();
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

  useComingBack(run?.status === "approved", look);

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
    return <PlanSkeleton>Loading your plan…</PlanSkeleton>;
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

  // After a reload their words come back once the revision agent is done; until
  // then the last ones in the plan belong to an earlier change.
  const request = asked
    ?? (agents.revision_agent === "completed" ? plan.revision_history?.at(-1)?.comments : undefined);
  const map = (
    <AgentMap
      key="map"
      agents={agents}
      log={log}
      plan={plan}
      asked={request}
      reconnecting={reconnecting}
      ahead={ahead}
      focus={follow}
    />
  );
  const aside = (
    <aside key="aside">
      <div className={styles.sticky}>
        {status === "failed" && (
          <Failed id={id} message={run.error} onResume={() => resumeAndShow(false)} onRefresh={refresh} />
        )}
        {(status === "awaiting_review" || status === "approved") && (
          <Review run={run} title={title} onRefresh={refresh} onResume={(comments) => {
            setAsked(comments);
            resumeAndShow(true);
          }} />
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
      owner={status === "approved" ? {
        bookings: run.bookings ?? {},
        packing: run.packing,
        // Plans are deleted after 30 days, so changes live with a saved trip.
        tripId: async () => run.saved_trip_id ?? (await saveTrip(id)).trip_id,
        // The packing list keeps itself up to date once the trip is saved.
        onChange: ({ packing }) => (packing && run.saved_trip_id ? undefined : refresh()),
      } : undefined}
      trip={status === "approved" ? run.saved_trip_id ?? undefined : undefined}
      people={status === "approved" ? {
        group: run.group,
        photos: run.photos,
        reminders: run.reminders,
        tripId: async () => run.saved_trip_id ?? (await saveTrip(id)).trip_id,
        onChange: refresh,
      } : undefined}
    />
  );

  return (
    <>
      <Sign title={title} art={!running}>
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

      {finished && <PlanStory id={id} approved={status === "approved"} />}

      <div className={running ? styles.stack : styles.columns}>
        {running ? [map, parts] : [parts, aside]}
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
