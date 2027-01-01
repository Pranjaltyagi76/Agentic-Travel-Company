"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { useMe } from "@/lib/account";
import { deleteTrip, listTrips } from "@/lib/api";
import { useKeepOffline } from "@/lib/offline";
import type { SavedTrip } from "@/lib/types";

import { Button } from "./Button";
import styles from "./SavedTrips.module.css";

const day = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium" });

function saved(trip: SavedTrip) {
  const date = new Date(trip.created_at);
  return Number.isNaN(date.getTime()) ? "" : `Saved ${day.format(date)}`;
}

export function SavedTrips() {
  const [trips, setTrips] = useState<SavedTrip[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [confirming, setConfirming] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const heading = useRef<HTMLHeadingElement>(null);
  const signedIn = !!useMe()?.user;
  // So their trips can be found without internet.
  useKeepOffline("/", ["/api/me", "/api/trips"]);

  useEffect(() => {
    if (!signedIn) return;
    listTrips().then(setTrips, () => setFailed(true));
  }, [signedIn]);

  async function remove(trip: SavedTrip) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await deleteTrip(trip.trip_id);
    } catch {
      setError(`We couldn’t delete ${trip.destination}. Try again.`);
      setBusy(false);
      return;
    }
    setTrips((all) => all?.filter((t) => t.trip_id !== trip.trip_id) ?? null);
    setConfirming("");
    setBusy(false);
    heading.current?.focus(); // The row that had focus is gone.
  }

  if (failed) {
    return (
      <section className={styles.trips} id="trips" aria-labelledby="trips-title">
        <h2 id="trips-title">Your saved trips</h2>
        <p className={styles.quiet}>We couldn’t load your saved trips. Reload the page to try again.</p>
      </section>
    );
  }
  if (!signedIn || !trips?.length) return null;

  return (
    <section className={styles.trips} id="trips" aria-labelledby="trips-title">
      <h2 id="trips-title" ref={heading} tabIndex={-1}>
        Your saved trips
      </h2>
      <ul>
        {trips.map((trip) => (
          <li key={trip.trip_id}>
            <div>
              <Link href={`/trip/${trip.trip_id}`}>{trip.destination}</Link>
              <span className={styles.quiet}>{trip.joined ? "You joined this trip’s group" : saved(trip)}</span>
            </div>
            {trip.joined ? null : confirming === trip.trip_id ? (
              <div className={styles.confirm} role="group" aria-label={`Delete ${trip.destination}?`}>
                <span>Delete it? Shared links will stop working, and its group, shared costs and photos go too.</span>
                <Button look="secondary" busy={busy && "Deleting…"} onClick={() => remove(trip)}>
                  Delete
                </Button>
                <Button look="secondary" onClick={() => setConfirming("")}>
                  Keep
                </Button>
              </div>
            ) : (
              <Button
                look="secondary"
                aria-label={`Delete ${trip.destination}`}
                onClick={() => setConfirming(trip.trip_id)}
              >
                Delete
              </Button>
            )}
          </li>
        ))}
      </ul>
      {error && (
        <p role="alert" className={styles.error}>
          {error}
        </p>
      )}
      <p className={styles.quiet}>
        Anyone with a trip’s link can see it. Only whoever saved it can delete it.
      </p>
    </section>
  );
}
