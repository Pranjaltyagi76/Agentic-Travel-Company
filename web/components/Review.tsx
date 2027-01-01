"use client";

import { Check, PencilLine } from "lucide-react";
import Link from "next/link";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { useAccount } from "@/lib/account";
import { ApiError, approve, requestChanges } from "@/lib/api";
import { limitMessage } from "@/lib/format";
import type { Run } from "@/lib/types";

import { Button } from "./Button";
import { TripActions } from "./TripActions";
import styles from "./Review.module.css";

type Props = {
  run: Run;
  title: string;
  /** The plan's status changed, or may have. */
  onRefresh: () => Promise<unknown>;
  /** The agents are working on the requested changes. */
  onResume: (comments: string) => void;
};

export function Review({ run, title, onRefresh, onResume }: Props) {
  const { refresh } = useAccount();
  const [changing, setChanging] = useState(false);
  const [comments, setComments] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [fieldError, setFieldError] = useState("");
  const field = useRef<HTMLTextAreaElement>(null);
  const done = useRef<HTMLHeadingElement>(null);
  const approvedHere = useRef(false);

  const approved = run.status === "approved";
  useEffect(() => {
    // The button that had focus is gone, so move it to the result.
    if (approved && approvedHere.current) done.current?.focus();
  }, [approved]);

  if (approved) {
    return (
      <section className={styles.panel} aria-labelledby="review">
        <h2 id="review" ref={done} tabIndex={-1}>
          Plan approved
        </h2>
        <p>
          We haven’t booked anything. Use the links beside each flight and hotel
          to check prices and book, then mark them as booked. You can still
          change days, flights and hotels yourself, as often as you like.
        </p>
        <TripActions runId={run.run_id} savedTripId={run.saved_trip_id} title={title} plan={run.plan} />
        <Link href="/">Plan another trip</Link>
      </section>
    );
  }

  async function send(action: () => Promise<unknown>, then: () => void) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await action();
      then();
    } catch (problem) {
      if (problem instanceof ApiError && problem.status === 409) {
        // Already reviewed, probably in another tab: show where it stands.
        await onRefresh();
      } else if (problem instanceof ApiError && problem.status === 429) {
        setError(limitMessage(problem.limit, problem.resetsAt));
      } else if (problem instanceof ApiError && problem.status === 401) {
        setError("Your sign-in has ended. Reload the page to sign in again.");
      } else {
        setError("That didn’t go through. Check your connection and try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  function submitChanges(event: FormEvent) {
    event.preventDefault();
    if (!comments.trim()) {
      setFieldError("Say what you’d like to change.");
      field.current?.focus();
      return;
    }
    setFieldError("");
    void send(
      () => requestChanges(run.run_id, comments),
      () => {
        void refresh(); // One change fewer left today.
        onResume(comments.trim());
      },
    );
  }

  return (
    <section className={styles.panel} aria-labelledby="review">
      <h2 id="review">Does this plan work for you?</h2>

      {changing ? (
        <form onSubmit={submitChanges} className={styles.form} noValidate>
          <label htmlFor="comments">What should change?</label>
          <p id="comments-hint" className={styles.hint}>
            Be specific, like “make it 3 days”, “keep it under ₹80,000” or “go
            to Goa instead”.
          </p>
          <textarea
            id="comments"
            ref={field}
            rows={3}
            maxLength={1000}
            autoFocus
            value={comments}
            onChange={(event) => setComments(event.target.value)}
            aria-describedby={
              fieldError ? "comments-hint comments-error" : "comments-hint"
            }
            aria-invalid={fieldError ? true : undefined}
          />
          {fieldError && (
            <p id="comments-error" role="alert" className={styles.error}>
              {fieldError}
            </p>
          )}
          <div className={styles.buttons}>
            <Button type="submit" busy={busy && "Sending…"}>
              Update plan
            </Button>
            {!busy && (
              <Button look="secondary" onClick={() => setChanging(false)}>
                Cancel
              </Button>
            )}
          </div>
        </form>
      ) : (
        <>
          <p>Approving doesn’t book anything.</p>
          <div className={styles.buttons}>
            <Button
              busy={busy && "Approving…"}
              onClick={() =>
                send(async () => {
                  await approve(run.run_id);
                  approvedHere.current = true;
                  await onRefresh();
                }, () => {})
              }
            >
              <Check size={20} strokeWidth={2.5} aria-hidden="true" />
              Approve plan
            </Button>
            {run.revisions_left > 0 && !busy && (
              <Button look="secondary" onClick={() => setChanging(true)}>
                <PencilLine size={20} aria-hidden="true" />
                Ask for changes
              </Button>
            )}
          </div>
          <p className={styles.hint}>
            {run.revisions_left > 0
              ? `You can ask for changes ${run.revisions_left} more ${run.revisions_left === 1 ? "time" : "times"}.`
              : "You’ve used all your changes for this plan. Approve it, or start a new one."}
          </p>
        </>
      )}
      {error && (
        <p role="alert" className={styles.error}>
          {error}
        </p>
      )}
    </section>
  );
}
