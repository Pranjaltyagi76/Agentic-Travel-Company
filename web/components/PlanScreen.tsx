"use client";

import { useEffect, useRef, useState } from "react";

import { ApiError, retry } from "@/lib/api";
import { count, money, sentence, tripTitle } from "@/lib/format";
import { steps as stepsOf } from "@/lib/progress";
import type { Requirements } from "@/lib/types";
import { useRun } from "@/lib/useRun";

import { Button } from "./Button";
import { Notice } from "./Notice";
import { Advice, BeforeYouGo, Costs, Flights, Hotels, Itinerary } from "./PlanParts";
import styles from "./PlanScreen.module.css";
import { Progress } from "./Progress";
import { Review } from "./Review";
import { Sign } from "./Sign";

function facts(trip: Requirements = {}) {
  return [
    trip.origin && `From ${trip.origin}`,
    trip.depart_date && `Leaving ${trip.depart_date}`,
    trip.travelers && count(trip.travelers, "traveller"),
    trip.budget && `${money(trip.budget)} budget`,
    trip.food_preference && `${sentence(trip.food_preference)} food`,
    ...(trip.interests ?? []).map(sentence),
  ].filter(Boolean) as string[];
}

export function PlanScreen({ id }: { id: string }) {
  const { load, run, agents, reconnecting, reload, refresh, resume } = useRun(id);
  const wasRunning = useRef(false);
  const [announcement, setAnnouncement] = useState("");
  // Set once the user sends the agents back to work from this page.
  const [follow, setFollow] = useState(false);
  const status = run?.status;

  useEffect(() => {
    if (wasRunning.current && status === "awaiting_review") {
      setAnnouncement("Your plan is ready to review.");
    }
    wasRunning.current = status === "running";
  }, [status]);

  const trip = run?.plan.extracted_requirements;
  const known = facts(trip);
  const title = tripTitle(trip);
  useEffect(() => {
    document.title = `${title} | AI Travel Company`;
  }, [title]);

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
          <Review run={run} onRefresh={refresh} onResume={() => resumeAndShow(true)} />
        )}
      </div>
    </aside>
  );

  const parts = (
    <div key="plan" className={styles.plan}>
      <Costs budget={plan.budget_report} state={stateOf("budget_agent")} />
      <Itinerary days={plan.itinerary} state={stateOf("itinerary_agent")} />
      <Flights
        flights={plan.flight_options}
        verified={plan.flight_verified}
        state={stateOf("flight_agent")}
      />
      <Hotels
        hotels={plan.hotel_options}
        verified={plan.hotel_verified}
        state={stateOf("hotel_agent")}
      />
      <BeforeYouGo plan={plan} state={stateOf("visa_agent", "weather_agent")} />
      {!running && <Advice plan={plan} />}
    </div>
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
