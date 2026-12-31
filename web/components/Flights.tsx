import { Plane } from "lucide-react";

import { AGENTS } from "@/lib/agents";
import { flightEnd, flightInTotal } from "@/lib/costs";
import { money } from "@/lib/format";
import type { Plan } from "@/lib/types";

import styles from "./Flights.module.css";
import { Origin, Part, type PartState } from "./PlanParts";
import { Bone } from "./Skeleton";

/** Flights in the shape of boarding passes: route on the ticket, fare on the stub. */
export function Flights({ plan, state }: { plan: Plan; state: PartState }) {
  const { flight_options: flights, extracted_requirements: trip } = plan;
  const chosen = flightInTotal(plan);
  return (
    <Part
      title="Flights"
      look={AGENTS.flight_agent}
      state={state}
      empty="We didn’t find any flights. Try an airline or booking site."
      skeleton={[1, 2, 3].map((n) => (
        <Bone key={n} height="7.5rem" />
      ))}
    >
      {!!flights?.length && (
        <>
          {!plan.flight_verified && (
            <Origin source={plan.flight_source} what="fares">
              Fares are for one adult, one way. Check the airline for times and
              the current fare.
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
                </div>
                <div className={styles.stub}>
                  {flight.estimated_price > 0 ? (
                    <p>
                      <strong>{money(flight.estimated_price)}</strong> each, one way
                    </p>
                  ) : (
                    <p>Price not found</p>
                  )}
                  {index === chosen && <p className={styles.chosen}>Used in your total</p>}
                </div>
              </li>
            ))}
          </ul>
        </>
      )}
    </Part>
  );
}

function End({ time, place, label }: { time?: string; place?: string; label: string }) {
  return (
    <p className={styles.end}>
      <span className={styles.label}>{label}</span>
      <strong>{time ?? place ?? "Not given"}</strong>
      {time && place && <span>{place}</span>}
    </p>
  );
}
