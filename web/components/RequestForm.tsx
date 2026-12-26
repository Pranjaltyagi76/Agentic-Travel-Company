"use client";

import { useRouter } from "next/navigation";
import { useRef, useState, type FormEvent } from "react";

import { ApiError, createRun } from "@/lib/api";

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

export function RequestForm() {
  const router = useRouter();
  const field = useRef<HTMLTextAreaElement>(null);
  const [query, setQuery] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (query.trim().length < MIN_LENGTH) {
      setError("Tell us where you want to go.");
      field.current?.focus();
      return;
    }
    setError("");
    setBusy(true);
    try {
      const { run_id } = await createRun(query);
      router.push(`/plan/${run_id}`);
    } catch (problem) {
      setBusy(false);
      setError(
        problem instanceof ApiError && problem.status < 500
          ? "We couldn’t read that request. Try wording it differently."
          : "We couldn’t reach the planner. Check your connection and try again.",
      );
    }
  }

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
      <Button type="submit" look="stone" busy={busy && "Starting your plan…"}>
        Plan my trip
      </Button>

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
