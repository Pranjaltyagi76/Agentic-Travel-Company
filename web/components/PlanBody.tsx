import type { PlanSource } from "@/lib/api";
import type { Plan } from "@/lib/types";

import {
  Advice,
  BeforeYouGo,
  Costs,
  Flights,
  Hotels,
  Itinerary,
  Offers,
  type PartState,
} from "./PlanParts";
import styles from "./PlanScreen.module.css";
import { TripMap } from "./TripMap";

/** Every part of a plan, in reading order. */
export function PlanBody({
  plan,
  stateOf = () => "settled",
  running = false,
  mapSource,
}: {
  plan: Plan;
  stateOf?: (...agents: string[]) => PartState;
  running?: boolean;
  /** Where to ask for the map; leave out while the plan may still change. */
  mapSource?: PlanSource;
}) {
  return (
    <div className={styles.plan}>
      <Costs budget={plan.budget_report} state={stateOf("budget_agent")} />
      <Itinerary days={plan.itinerary} state={stateOf("itinerary_agent")} />
      {mapSource && !!plan.itinerary?.length && (
        // A new revision is a new set of places.
        <TripMap key={plan.revision_count ?? 0} source={mapSource} />
      )}
      <Flights
        flights={plan.flight_options}
        verified={plan.flight_verified}
        state={stateOf("flight_agent")}
      />
      <Hotels
        hotels={plan.hotel_options}
        verified={plan.hotel_verified}
        state={stateOf("hotel_agent")}
      />
      <BeforeYouGo plan={plan} state={stateOf("visa_agent", "weather_agent")} />
      {!running && <Advice plan={plan} />}
      {!running && <Offers offers={plan.deals_report?.offers} />}
    </div>
  );
}
