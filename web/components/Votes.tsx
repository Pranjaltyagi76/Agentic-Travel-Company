"use client";

import { ThumbsUp } from "lucide-react";
import { useState } from "react";

import { saveProblem, vote } from "@/lib/api";
import type { BookingKind } from "@/lib/types";

import styles from "./Group.module.css";
import type { People } from "./PlanBody";

/** Who in the group would pick this flight or hotel, and a button to agree. */
export function Votes({ people, kind, option, about }: {
  people: People;
  kind: BookingKind;
  option: number;
  about: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const group = people.group;
  if (!group) return null;

  const voters = group.votes.filter((v) => v.kind === kind && v.option === option).map((v) => v.member);
  const mine = voters.includes(group.me);
  const names = group.members.filter(({ id }) => voters.includes(id)).map(({ id, name }) => (id === group.me ? "You" : name));

  async function toggle() {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await people.onChange(await vote(await people.tripId(), kind, mine ? null : option));
    } catch (problem) {
      setError(saveProblem(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className={styles.votes}>
      <button type="button" className={styles.link} aria-disabled={busy || undefined} onClick={toggle}>
        {mine ? "Take back vote" : "Vote for this"}
        <span className="sr-only">: {about}</span>
      </button>
      {!!names.length && (
        <p>
          <ThumbsUp size={14} aria-hidden="true" /> {names.length}: {names.join(", ")}
        </p>
      )}
      {error && <p role="alert" className={styles.error}>{error}</p>}
    </div>
  );
}
