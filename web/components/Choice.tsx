"use client";

import { useEffect, useRef, useState } from "react";

import { saveProblem } from "@/lib/api";

import styles from "./Choice.module.css";

/** Says which option the total uses, and lets the owner pick another. */
export function Choice({ chosen, pick, about, className }: {
  chosen: boolean;
  /** Leave out when this option can't be picked. */
  pick?: () => Promise<unknown>;
  /** Tells the buttons apart, for screen readers. */
  about: string;
  className: string;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const label = useRef<HTMLParagraphElement>(null);
  const picked = useRef(false);

  useEffect(() => {
    // The button that had focus is gone, so move it to what it did.
    if (chosen && picked.current) label.current?.focus();
    picked.current = false;
  }, [chosen]);

  if (chosen) return <p ref={label} tabIndex={-1} className={className}>Used in your total</p>;
  if (!pick) return null;

  async function use() {
    if (busy) return;
    setBusy(true);
    setError("");
    picked.current = true;
    try {
      await pick!();
    } catch (problem) {
      picked.current = false;
      setError(saveProblem(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <button type="button" className={styles.use} aria-disabled={busy || undefined} onClick={use}>
        {busy ? "Updating…" : "Use in my total"}
        <span className="sr-only">: {about}</span>
      </button>
      {error && <p role="alert" className={styles.error}>{error}</p>}
    </>
  );
}
