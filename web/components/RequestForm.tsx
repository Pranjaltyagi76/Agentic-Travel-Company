"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { restoreDraft, saveDraft, signIn, useAccount } from "@/lib/account";
import { ApiError, createRun } from "@/lib/api";
import { filledIn, NO_DETAILS, problemWith, type Details } from "@/lib/details";
import { limitMessage, resetTime } from "@/lib/format";
import type { Me } from "@/lib/types";

import { Button } from "./Button";
import { ExampleTrips } from "./ExampleTrips";
import { TripDetails } from "./TripDetails";
import styles from "./RequestForm.module.css";

// The API's own limits (NewRun in backend/main.py).
const MIN_LENGTH = 3;
const MAX_LENGTH = 1000;

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

/** What the person can do today, shown under the button. */
function allowance(me: Me) {
  const limits = me.limits;
  if (!me.user || !limits) {
    return me.signin_available
      ? `You’ll sign in with Google first. Everyone can plan ${plural(me.trips_per_day, "trip", "trips")} a day.`
      : "";
  }
  if (limits.paused || !limits.trips_left) return limitMessage(limits.paused ? "everyone" : "trips", limits.resets_at);
  return `You have ${plural(limits.trips_left, "trip", "trips")} left today. More from ${resetTime(limits.resets_at)}.`;
}

const SIGN_IN_PROBLEMS: Record<string, string> = {
  failed: "Signing in with Google didn’t work. Try again.",
  cancelled: "You didn’t finish signing in, so we haven’t started your plan.",
};

export function RequestForm({ signin }: { signin?: string }) {
  const router = useRouter();
  const { state, refresh } = useAccount();
  const me = state.status === "ready" ? state.me : undefined;
  const field = useRef<HTMLTextAreaElement>(null);
  const button = useRef<HTMLButtonElement>(null);
  const [query, setQuery] = useState("");
  const [details, setDetails] = useState(NO_DETAILS);
  const [problem, setProblem] = useState<{ field: keyof Details; message: string }>();
  const [error, setError] = useState(SIGN_IN_PROBLEMS[signin ?? ""] ?? "");
  const [busy, setBusy] = useState<string | false>(false);
  const [restored, setRestored] = useState(false);

  const known = state.status !== "loading";
  // Back from signing in: put back what they typed.
  useEffect(() => {
    if (!known) return;
    restoreDraft((draft, kept) => {
      setQuery(draft);
      setDetails(kept);
      setRestored(true);
      button.current?.focus();
    });
  }, [known]);

  function goSignIn() {
    saveDraft(query, details);
    setBusy("Taking you to Google…");
    signIn("/");
  }

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    setRestored(false);
    if (query.trim().length < MIN_LENGTH) {
      setError("Tell us where you want to go.");
      field.current?.focus();
      return;
    }
    const wrong = problemWith(details);
    setProblem(wrong);
    if (wrong) {
      setError("");
      document.getElementById(wrong.field)?.focus();
      return;
    }
    if (me && !me.user) {
      if (me.signin_available) goSignIn();
      else setError("Sign-in isn’t available right now, so we can’t start a plan. Try again later.");
      return;
    }
    if (me?.limits && (me.limits.paused || !me.limits.trips_left)) {
      setError(limitMessage(me.limits.paused ? "everyone" : "trips", me.limits.resets_at));
      return;
    }
    setError("");
    setBusy("Starting your plan…");
    try {
      const { run_id } = await createRun(query, filledIn(details));
      void refresh(); // One trip fewer left today.
      router.push(`/plan/${run_id}`);
    } catch (failure) {
      const status = failure instanceof ApiError ? failure.status : 0;
      if (status === 401) {
        goSignIn(); // The sign-in ran out.
        return;
      }
      setBusy(false);
      if (status === 429) {
        setError(limitMessage((failure as ApiError).limit, (failure as ApiError).resetsAt));
        void refresh();
        return;
      }
      setError(
        status && status < 500
          ? "We couldn’t read that request. Try wording it differently."
          : "We couldn’t reach the planner. Check your connection and try again.",
      );
    }
  }

  const note = me ? allowance(me) : "";

  return (
    <form onSubmit={submit} className={styles.form} noValidate>
      <label htmlFor="query">Describe your trip</label>
      <p id="query-hint" className={styles.hint}>
        Say where to, how long, your total budget and where you’re starting
        from. If you leave out the start, we’ll assume Delhi.
      </p>
      <textarea
        id="query"
        ref={field}
        rows={3}
        maxLength={MAX_LENGTH}
        value={query}
        onChange={(event) => setQuery(event.target.value)}
        aria-describedby={error ? "query-hint query-error" : "query-hint"}
        aria-invalid={error ? true : undefined}
      />
      {error && (
        <p id="query-error" role="alert" className={styles.error}>
          {error}
        </p>
      )}
      <TripDetails
        details={details}
        problem={problem}
        onChange={(change) => {
          setDetails((before) => ({ ...before, ...change }));
          setProblem(undefined);
        }}
      />
      <p role="status" className={styles.restored}>
        {restored && "You’re signed in. Check your trip, then plan it."}
      </p>
      <Button ref={button} type="submit" look="stone" busy={busy}>
        Plan my trip
      </Button>
      {note && <p className={styles.allowance}>{note}</p>}

      <ExampleTrips
        chosen={query}
        onChoose={(example) => {
          setQuery(example);
          setError("");
          field.current?.focus();
        }}
      />
    </form>
  );
}
