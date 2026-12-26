"use client";

import { useRouter } from "next/navigation";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { restoreDraft, saveDraft, signIn, useAccount } from "@/lib/account";
import { ApiError, createRun } from "@/lib/api";
import { limitMessage, resetTime } from "@/lib/format";
import type { Me } from "@/lib/types";

import { Button } from "./Button";
import styles from "./RequestForm.module.css";

const EXAMPLES = [
  "5 days in Bali from Delhi for 2 people, under ₹1.5 lakh. We love beaches.",
  "A long weekend in Jaipur from Mumbai for forts and street food, under ₹25,000",
  "8 days in Japan from Bengaluru for a family of 4, budget ₹8 lakh",
];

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
  const [error, setError] = useState(SIGN_IN_PROBLEMS[signin ?? ""] ?? "");
  const [busy, setBusy] = useState<string | false>(false);
  const [restored, setRestored] = useState(false);

  const known = state.status !== "loading";
  // Back from signing in: put back what they typed.
  useEffect(() => {
    if (!known) return;
    restoreDraft((draft) => {
      setQuery(draft);
      setRestored(true);
      button.current?.focus();
    });
  }, [known]);

  function goSignIn() {
    saveDraft(query);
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
      const { run_id } = await createRun(query);
      void refresh(); // One trip fewer left today.
      router.push(`/plan/${run_id}`);
    } catch (problem) {
      const status = problem instanceof ApiError ? problem.status : 0;
      if (status === 401) {
        goSignIn(); // The sign-in ran out.
        return;
      }
      setBusy(false);
      if (status === 429) {
        setError(limitMessage((problem as ApiError).limit, (problem as ApiError).resetsAt));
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
        Say how long, how many people, your total budget and where you’re
        starting from. If you leave out the start, we’ll assume Delhi.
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
      <p role="status" className={styles.restored}>
        {restored && "You’re signed in. Check your trip, then plan it."}
      </p>
      <Button ref={button} type="submit" look="stone" busy={busy}>
        Plan my trip
      </Button>
      {note && <p className={styles.allowance}>{note}</p>}

      <p id="examples" className={styles.examplesLabel}>
        Or start from an example
      </p>
      <ul className={styles.examples} aria-labelledby="examples">
        {EXAMPLES.map((example) => (
          <li key={example}>
            <button
              type="button"
              onClick={() => {
                setQuery(example);
                setError("");
                field.current?.focus();
              }}
            >
              {example}
            </button>
          </li>
        ))}
      </ul>
    </form>
  );
}
