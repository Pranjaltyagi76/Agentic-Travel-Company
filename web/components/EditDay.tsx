"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";

import { saveProblem } from "@/lib/api";
import type { Day } from "@/lib/types";

import { Button } from "./Button";
import styles from "./EditDay.module.css";

const FIELDS = [
  ["breakfast", "Breakfast"],
  ["morning_activity", "Morning"],
  ["lunch", "Lunch"],
  ["afternoon_activity", "Afternoon"],
  ["dinner", "Dinner"],
] as const;

// The API's own limits (backend/trip_edits.py).
const MAX_PLACES = 8;
const MAX_PLACE = 80;

/** Change one day by hand. What is emptied is left out of the day. */
export function EditDay({ day, onSave, onClose }: {
  day: Day;
  onSave: (day: Day) => Promise<unknown>;
  onClose: () => void;
}) {
  const [draft, setDraft] = useState(() => ({
    ...Object.fromEntries(FIELDS.map(([key]) => [key, day[key] ?? ""])) as Record<(typeof FIELDS)[number][0], string>,
    places: [...new Set(day.places)].join("\n"),
  }));
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ at: "first" | "places" | "form"; message: string }>();
  const first = useRef<HTMLTextAreaElement>(null);
  const placesField = useRef<HTMLTextAreaElement>(null);
  useEffect(() => first.current?.focus(), []);

  const id = `day-${day.day}`;
  const change = (key: keyof typeof draft) => (event: { target: { value: string } }) =>
    setDraft({ ...draft, [key]: event.target.value });

  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const places = [...new Set(draft.places.split("\n").map((name) => name.trim()).filter(Boolean))];
    if (!FIELDS.some(([key]) => draft[key].trim())) {
      setProblem({ at: "first", message: "Fill in at least one part of the day." });
      return first.current?.focus();
    }
    if (places.length > MAX_PLACES || places.some((name) => name.length > MAX_PLACE)) {
      setProblem({ at: "places", message: `List up to ${MAX_PLACES} places, each up to ${MAX_PLACE} letters long.` });
      return placesField.current?.focus();
    }
    setBusy(true);
    setProblem(undefined);
    try {
      await onSave({ ...draft, day: day.day, places });
      onClose();
    } catch (error) {
      setProblem({ at: "form", message: saveProblem(error) });
      setBusy(false);
    }
  }

  const wrong = (at: "first" | "places") => problem?.at === at || undefined;

  return (
    <form className={styles.form} onSubmit={save} noValidate aria-label={`Edit day ${day.day}`}>
      {FIELDS.map(([key, label], index) => (
        <div key={key} className={styles.field}>
          <label htmlFor={`${id}-${key}`}>{label}</label>
          <textarea id={`${id}-${key}`} ref={index ? undefined : first} rows={2} maxLength={300} value={draft[key]}
            onChange={change(key)} aria-invalid={index ? undefined : wrong("first")}
            aria-describedby={!index && wrong("first") ? `${id}-problem` : undefined} />
        </div>
      ))}
      <div className={styles.field}>
        <label htmlFor={`${id}-places`}>Places on the map</label>
        <textarea id={`${id}-places`} ref={placesField} rows={3} value={draft.places} onChange={change("places")}
          aria-invalid={wrong("places")} aria-describedby={`${id}-hint${wrong("places") ? ` ${id}-problem` : ""}`} />
        <p id={`${id}-hint`} className={styles.hint}>One on each line, in the order you’ll visit them</p>
      </div>
      {problem && <p id={`${id}-problem`} role="alert" className={styles.error}>{problem.message}</p>}
      <div className={styles.buttons}>
        <Button type="submit" busy={busy && "Saving…"}>Save day</Button>
        {!busy && <Button look="secondary" onClick={onClose}>Cancel</Button>}
      </div>
    </form>
  );
}
