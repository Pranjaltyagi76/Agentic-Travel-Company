"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, getTrip } from "@/lib/api";
import { tripFacts, tripTitle } from "@/lib/format";
import type { Bookings, Plan } from "@/lib/types";

import { Button } from "./Button";
import { Notice } from "./Notice";
import { PlanBody } from "./PlanBody";
import styles from "./PlanScreen.module.css";
import { Sign } from "./Sign";
import { PlanSkeleton } from "./Skeleton";
import { TripActions } from "./TripActions";

type Load =
  | { state: "loading" }
  | { state: "missing" }
  | { state: "unreachable" }
  | { state: "ready"; plan: Plan; mine: boolean; bookings: Bookings };

/** A saved trip, read-only for everyone but its owner, who can note bookings. */
export function SharedTrip({ id }: { id: string }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  // Only sets state once the answer arrives, so it can run from an effect.
  const fetchTrip = useCallback(() => {
    getTrip(id).then(
      ({ plan, mine = false, bookings = {} }) => setLoad({ state: "ready", plan, mine, bookings }),
      (problem) =>
        setLoad({
          state: problem instanceof ApiError && problem.status < 500 ? "missing" : "unreachable",
        }),
    );
  }, [id]);

  useEffect(fetchTrip, [fetchTrip]);

  const tryAgain = () => {
    setLoad({ state: "loading" });
    fetchTrip();
  };

  const trip = load.state === "ready" ? load.plan.extracted_requirements : undefined;
  const title = tripTitle(trip);
  useEffect(() => {
    if (load.state === "ready") document.title = `${title} | AI Travel Company`;
  }, [load.state, title]);

  if (load.state === "missing") {
    return (
      <Notice title="We can’t find this trip" link>
        Check that you have the whole address. If you do, whoever saved the trip
        may have deleted it.
      </Notice>
    );
  }
  if (load.state === "unreachable") {
    return (
      <Notice title="We couldn’t load this trip" action={<Button onClick={tryAgain}>Try again</Button>}>
        Check your connection and try again.
      </Notice>
    );
  }
  if (load.state === "loading") {
    return <PlanSkeleton>Loading the trip…</PlanSkeleton>;
  }

  const facts = tripFacts(trip);
  return (
    <>
      <Sign title={title}>
        {!!facts.length && (
          <ul className={styles.facts} aria-label="About this trip">
            {facts.map((fact) => (
              <li key={fact}>{fact}</li>
            ))}
          </ul>
        )}
      </Sign>
      <div className={styles.columns}>
        <PlanBody
          key="plan"
          plan={load.plan}
          mapSource={`/trips/${id}`}
          booking={load.mine ? {
            bookings: load.bookings,
            tripId: async () => id,
            onChange: (bookings) => setLoad({ ...load, bookings }),
          } : undefined}
        />
        <aside key="aside">
          <section className={`${styles.sticky} ${styles.panel}`} aria-labelledby="shared">
            <h2 id="shared">{load.mine ? "Your saved trip" : "A shared plan"}</h2>
            <p>
              {load.mine
                ? "People you share the link with see the plan, but not what you’ve booked or paid."
                : "Someone saved this trip plan and shared it with you. Prices are estimates, so check them before you book."}
            </p>
            <TripActions tripId={id} title={title} />
            <Link href="/">{load.mine ? "Plan another trip" : "Plan your own trip"}</Link>
          </section>
        </aside>
      </div>
    </>
  );
}
