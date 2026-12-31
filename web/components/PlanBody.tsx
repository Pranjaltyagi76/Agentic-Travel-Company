import type { PlanSource } from "@/lib/api";
import type { Plan } from "@/lib/types";

import { Costs } from "./Costs";
import { Flights } from "./Flights";
import { Hotels } from "./Hotels";
import { Itinerary } from "./Itinerary";
import {
  Advice,
  BeforeYouGo,
  Offers,
  type PartState,
} from "./PlanParts";
import parts from "./PlanParts.module.css";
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
    <div className={running ? `${styles.plan} ${parts.arriving}` : styles.plan}>
      <Costs plan={plan} state={stateOf("budget_agent")} />
      <Itinerary days={plan.itinerary} state={stateOf("itinerary_agent")} />
      {mapSource && !!plan.itinerary?.length && (
        // A new revision is a new set of places.
        <TripMap key={plan.revision_count ?? 0} source={mapSource} />
      )}
      <Flights plan={plan} state={stateOf("flight_agent")} />
      <Hotels plan={plan} state={stateOf("hotel_agent")} />
      <BeforeYouGo plan={plan} state={stateOf("visa_agent", "weather_agent")} />
      {!running && <Advice plan={plan} />}
      {!running && <Offers offers={plan.deals_report?.offers} />}
    </div>
  );
}
