"use client";

import { Bookmark, CalendarPlus, Download, Share2 } from "lucide-react";
import Link from "next/link";
import { useRef, useState } from "react";

import { calendarUrl, pdfUrl, saveTrip } from "@/lib/api";
import type { Plan } from "@/lib/types";

import { Button } from "./Button";
import buttons from "./Button.module.css";
import styles from "./TripActions.module.css";

type Props = { title: string; plan: Plan } & (
  /** An approved plan: it can be saved, and sharing saves it. */
  | { runId: string; savedTripId?: string | null; tripId?: never }
  /** A saved trip, opened from its link. */
  | { tripId: string; runId?: never; savedTripId?: never }
);

export function TripActions({ runId, savedTripId, tripId: givenTrip, title, plan }: Props) {
  const [savedHere, setTripId] = useState<string>();
  // Noting a booking saves the plan too, after this was first shown.
  const tripId = givenTrip ?? savedTripId ?? savedHere;
  const [busy, setBusy] = useState<"save" | "share" | false>(false);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [link, setLink] = useState("");
  const shareButton = useRef<HTMLButtonElement>(null);

  async function ensureSaved() {
    if (tripId) return tripId;
    const { trip_id } = await saveTrip(runId!);
    setTripId(trip_id);
    return trip_id;
  }

  async function run(action: "save" | "share", work: () => Promise<void>) {
    if (busy) return;
    setBusy(action);
    setError("");
    setStatus("");
    try {
      await work();
    } catch {
      setError("That didn’t go through. Check your connection and try again.");
    } finally {
      setBusy(false);
    }
  }

  const save = () =>
    run("save", async () => {
      await ensureSaved();
      // The save button is gone: keep focus on the next thing to do.
      shareButton.current?.focus();
    });

  const share = () =>
    run("share", async () => {
      const url = `${location.origin}/trip/${await ensureSaved()}`;
      if (navigator.share) {
        try {
          await navigator.share({ title, url });
          return;
        } catch (problem) {
          if ((problem as Error).name === "AbortError") return;
        }
      }
      try {
        await navigator.clipboard.writeText(url);
        setStatus("Link copied. People with it can see this plan but can’t change it.");
      } catch {
        setLink(url); // Let them copy it themselves.
      }
    });

  const source = tripId ? (`/trips/${tripId}` as const) : (`/runs/${runId}` as const);

  return (
    <div className={styles.actions}>
      {runId && !tripId && (
        <Button busy={busy === "save" && "Saving…"} onClick={save}>
          <Bookmark size={20} aria-hidden="true" />
          Save to your trips
        </Button>
      )}
      <Button ref={shareButton} look="secondary" busy={busy === "share" && "Getting the link…"} onClick={share}>
        <Share2 size={20} aria-hidden="true" />
        Share a link
      </Button>
      <a
        className={`${buttons.button} ${buttons.secondary}`}
        href={pdfUrl(source)}
        download
      >
        <Download size={20} aria-hidden="true" />
        Download PDF
      </a>
      {/* A calendar needs to know which days. */}
      {!!plan.extracted_requirements?.depart_date && !!plan.itinerary?.length && (
        <a className={`${buttons.button} ${buttons.secondary}`} href={calendarUrl(source)} download>
          <CalendarPlus size={20} aria-hidden="true" />
          Add to calendar
        </a>
      )}
      <p role="status" className={styles.status}>
        {runId && tripId && (
          <>
            Saved to <Link href="/#trips">your saved trips</Link>.
          </>
        )}
      </p>
      <p role="status" className={styles.status}>
        {status}
      </p>
      {link && (
        <label className={styles.copy}>
          Copy this link to share the plan
          <input readOnly value={link} onFocus={(event) => event.target.select()} />
        </label>
      )}
      {error && (
        <p role="alert" className={styles.error}>
          {error}
        </p>
      )}
    </div>
  );
}
