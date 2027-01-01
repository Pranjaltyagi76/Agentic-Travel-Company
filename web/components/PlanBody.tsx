import type { PlanSource } from "@/lib/api";
import { withBookings } from "@/lib/costs";
import type { Bookings as Booked, Plan } from "@/lib/types";

import { Bookings } from "./Bookings";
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
  plan: estimated,
  stateOf = () => "settled",
  running = false,
  mapSource,
  booking,
}: {
  plan: Plan;
  stateOf?: (...agents: string[]) => PartState;
  running?: boolean;
  /** Where to ask for the map; leave out while the plan may still change. */
  mapSource?: PlanSource;
  /** For the owner of an approved plan, who can note what they booked. */
  booking?: { bookings: Booked; tripId: () => Promise<string>; onChange: (bookings: Booked) => unknown };
}) {
  const plan = { ...estimated, budget_report: withBookings(estimated.budget_report, booking?.bookings) };
  return (
    <div className={running ? `${styles.plan} ${parts.arriving}` : styles.plan}>
      <Costs plan={plan} state={stateOf("budget_agent")} bookings={booking?.bookings} />
      {booking && <Bookings plan={estimated} {...booking} />}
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
