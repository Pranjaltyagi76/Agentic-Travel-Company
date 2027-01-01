"use client";

import { useEffect, useRef, useState } from "react";

import { saveProblem } from "@/lib/api";

import { Button } from "./Button";
import styles from "./Group.module.css";

/** A small button that asks once more before doing what can't be undone. */
export function Confirm({ label, about, question, yes, busy, onYes }: {
  label: string;
  /** Tells the buttons apart, for screen readers. */
  about?: string;
  question: string;
  yes: string;
  busy: string;
  onYes: () => Promise<unknown>;
}) {
  const [asking, setAsking] = useState(false);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState("");
  const opener = useRef<HTMLButtonElement>(null);
  const keep = useRef<HTMLButtonElement>(null);
  const asked = useRef(false);

  useEffect(() => {
    if (asking) keep.current?.focus();
    else if (asked.current) opener.current?.focus();
    asked.current = asking;
  }, [asking]);

  if (!asking) {
    return (
      <button ref={opener} type="button" className={styles.link} onClick={() => setAsking(true)}>
        {label}
        {about && <span className="sr-only">: {about}</span>}
      </button>
    );
  }

  async function go() {
    setWorking(true);
    setError("");
    try {
      await onYes();
      setAsking(false);
    } catch (problem) {
      setError(saveProblem(problem));
    } finally {
      setWorking(false);
    }
  }

  return (
    <div className={styles.confirm} role="group" aria-label={question}>
      <p>{question}</p>
      <Button look="secondary" busy={working && busy} onClick={go}>{yes}</Button>
      {!working && <Button ref={keep} look="secondary" onClick={() => setAsking(false)}>Cancel</Button>}
      {error && <p role="alert" className={styles.error}>{error}</p>}
    </div>
  );
}
