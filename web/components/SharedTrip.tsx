"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, getTrip } from "@/lib/api";
import { tripFacts, tripTitle } from "@/lib/format";
import type { Bookings, Group, PackingItem, Photo, Plan } from "@/lib/types";
import { useComingBack } from "@/lib/useComingBack";

import { Button } from "./Button";
import { JoinGroup } from "./Group";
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
  | { state: "ready"; plan: Plan; mine: boolean; bookings: Bookings; packing?: PackingItem[] | null; group?: Group | null;
      photos?: Photo[] | null; reminders?: boolean };

/** A saved trip. Only its owner can change it; its group can vote and share costs. */
export function SharedTrip({ id, invite }: { id: string; invite?: string }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  // Only sets state once the answer arrives, so it can run from an effect.
  const fetchTrip = useCallback(() => {
    getTrip(id).then(
      ({ plan, mine = false, bookings = {}, ...rest }) => setLoad({ state: "ready", plan, mine, bookings, ...rest }),
      (problem) =>
        setLoad((now) => {
          const missing = problem instanceof ApiError && problem.status < 500;
          // Looking again failed: what is shown still stands.
          return now.state === "ready" && !missing ? now : { state: missing ? "missing" : "unreachable" };
        }),
    );
  }, [id]);

  useEffect(fetchTrip, [fetchTrip]);
  useComingBack(load.state === "ready", fetchTrip);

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
  const joined = !!load.group && !load.mine;
  const change = (changed: Partial<typeof load>) =>
    setLoad((now) => (now.state === "ready" ? { ...now, ...changed } : now));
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
      {invite && !load.mine && !load.group && (
        <JoinGroup tripId={id} code={invite} onJoin={(changed) => {
          change(changed);
          // Used, so keep it out of bookmarks and screenshots.
          window.history.replaceState(null, "", `/trip/${id}`);
        }} />
      )}
      <div className={styles.columns}>
        <PlanBody
          key="plan"
          plan={load.plan}
          mapSource={`/trips/${id}`}
          owner={load.mine ? {
            bookings: load.bookings,
            packing: load.packing,
            tripId: async () => id,
            onChange: change,
          } : undefined}
          trip={id}
          people={load.mine || load.group ? {
            group: load.group,
            photos: load.photos,
            reminders: load.reminders,
            tripId: async () => id,
            onChange: change,
          } : undefined}
        />
        <aside key="aside">
          <section className={`${styles.sticky} ${styles.panel}`} aria-labelledby="shared">
            <h2 id="shared">{load.mine ? "Your saved trip" : joined ? "Your group’s trip" : "A shared plan"}</h2>
            <p>
              {load.mine
                ? "People you share the link with see the plan and your changes to it, but not your bookings, packing list, photos or group."
                : joined
                ? "Whoever made this plan can change it. You can vote on flights and hotels and share costs with the group."
                : "Someone saved this trip plan and shared it with you. Prices are estimates, so check them before you book."}
            </p>
            <TripActions tripId={id} title={title} plan={load.plan} />
            <Link href="/">{load.mine ? "Plan another trip" : "Plan your own trip"}</Link>
          </section>
        </aside>
      </div>
    </>
  );
}
