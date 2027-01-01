import { Plane } from "lucide-react";

import { AGENTS } from "@/lib/agents";
import { bookableDates, flightsUrl } from "@/lib/booking";
import { flightEnd, flightInTotal, returnFare } from "@/lib/costs";
import { money } from "@/lib/format";
import type { Plan } from "@/lib/types";

import { Choice } from "./Choice";
import styles from "./Flights.module.css";
import type { People } from "./PlanBody";
import { Estimate, Origin, Part, type PartState } from "./PlanParts";
import { SiteLink } from "./SiteLink";
import { Bone } from "./Skeleton";
import { Votes } from "./Votes";

/** Flights in the shape of boarding passes: route on the ticket, fare on the stub. */
export function Flights({ plan, state, choose, people }: {
  plan: Plan;
  state: PartState;
  /** For the owner, until they book one: use this option in the total. */
  choose?: (option: number) => Promise<unknown>;
  people?: People;
}) {
  const { flight_options: flights, extracted_requirements: trip } = plan;
  const chosen = flightInTotal(plan);
  const settled = state === "settled";
  // When everything is an estimate, the line above the flights already says so.
  const estimates = plan.flight_source !== "LLM" && flights?.some(
    (flight) => flight.price_estimated && flight.estimated_price > 0,
  );
  return (
    <Part
      title="Flights"
      look={AGENTS.flight_agent}
      state={state}
      empty="We didn’t find any flights."
      instead={<SiteLink href={flightsUrl(trip)}>Search on Google Flights</SiteLink>}
      skeleton={[1, 2, 3].map((n) => (
        <Bone key={n} height="7.5rem" />
      ))}
    >
      {!!flights?.length && (
        <>
          {!plan.flight_verified && (
            <Origin source={plan.flight_source} what="fares">
              {estimates && "“AI estimate” marks fares the pages we found didn’t give. "}
              Fares are for one adult, going and coming back. Check live times
              and fares before you book.
            </Origin>
          )}
          <ul className={styles.passes}>
            {flights.map((flight, index) => (
              <li key={index} className={styles.pass}>
                <div className={styles.ticket}>
                  <h3>{flight.airline}</h3>
                  <div className={styles.route}>
                    <End {...flightEnd(flight.departure, trip?.origin)} label="Leaves" />
                    <span className={styles.path} aria-hidden="true">
                      <Plane size={20} />
                    </span>
                    <End {...flightEnd(flight.arrival, trip?.destination)} label="Arrives" />
                  </div>
                  {people && settled && plan.flight_source !== "Dummy" && (
                    <Votes people={people} kind="flight" option={index} about={flight.airline} />
                  )}
                </div>
                <div className={styles.stub}>
                  {flight.estimated_price > 0 ? (
                    <p>
                      <strong>{money(returnFare(flight))}</strong> each, return{" "}
                      {flight.price_estimated && <Estimate />}
                    </p>
                  ) : (
                    <p>Price not found</p>
                  )}
                  <Choice chosen={index === chosen} about={flight.airline} className={styles.chosen}
                    pick={settled && choose && flight.estimated_price > 0 ? () => choose(index) : undefined} />
                  {settled && plan.flight_source !== "Dummy" && (
                    <SiteLink href={flightsUrl(trip, flight.airline)} about={flight.airline}>
                      Check fares
                    </SiteLink>
                  )}
                </div>
              </li>
            ))}
          </ul>
          {settled && (
            <div>
              <SiteLink href={flightsUrl(trip)}>Compare all airlines on Google Flights</SiteLink>
              {!bookableDates(trip ?? {}) && <ChooseDates />}
            </div>
          )}
        </>
      )}
    </Part>
  );
}

/** The links can't carry dates the trip doesn't have. */
export const ChooseDates = () => (
  <p className={styles.dates}>Your plan has no dates to fill in, so choose them on the site.</p>
);

function End({ time, place, label }: { time?: string; place?: string; label: string }) {
  return (
    <p className={styles.end}>
      <span className={styles.label}>{label}</span>
      <strong>{time ?? place ?? "Not given"}</strong>
      {time && place && <span>{place}</span>}
    </p>
  );
}
