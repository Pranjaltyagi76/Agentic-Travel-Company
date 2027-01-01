import { chooseOption, editDay, savePacking, type PlanSource } from "@/lib/api";
import { withBookings } from "@/lib/costs";
import { tripTitle } from "@/lib/format";
import type { BookingKind, Bookings as Booked, Group, PackingItem, Photo, Plan } from "@/lib/types";

import { Bookings } from "./Bookings";
import { Costs } from "./Costs";
import { GroupMembers } from "./Group";
import { Flights } from "./Flights";
import { Hotels } from "./Hotels";
import { Itinerary } from "./Itinerary";
import { OnTrip } from "./OnTrip";
import { Packing } from "./Packing";
import { Photos } from "./Photos";
import {
  Advice,
  BeforeYouGo,
  Offers,
  type PartState,
} from "./PlanParts";
import parts from "./PlanParts.module.css";
import styles from "./PlanScreen.module.css";
import { SharedCosts } from "./SharedCosts";
import { TripMap } from "./TripMap";

/** What the owner of an approved plan can do with it. */
export type Owner = {
  bookings: Booked;
  packing?: PackingItem[] | null;
  /** The saved trip that holds their changes, saving the plan first if needed. */
  tripId: () => Promise<string>;
  onChange: (changed: { plan?: Plan; bookings?: Booked; packing?: PackingItem[] }) => unknown;
};

/** What the people going share. An owner may not have a group yet. */
export type People = {
  group?: Group | null;
  photos?: Photo[] | null;
  reminders?: boolean;
  tripId: () => Promise<string>;
  onChange: (changed: { group?: Group | null; photos?: Photo[]; reminders?: boolean }) => unknown;
};

/** Every part of a plan, in reading order. */
export function PlanBody({
  plan: estimated,
  stateOf = () => "settled",
  running = false,
  mapSource,
  owner,
  people,
  trip,
}: {
  plan: Plan;
  stateOf?: (...agents: string[]) => PartState;
  running?: boolean;
  /** Where to ask for the map; leave out while the plan may still change. */
  mapSource?: PlanSource;
  owner?: Owner;
  people?: People;
  /** The saved trip, once an approved plan has one. */
  trip?: string;
}) {
  const plan = { ...estimated, budget_report: withBookings(estimated.budget_report, owner?.bookings) };
  // What is booked already counts at the price that was paid.
  const choose = (kind: BookingKind) =>
    owner && !owner.bookings[kind] && plan[`${kind}_source`] !== "Dummy" && estimated.budget_report?.estimated_trip_cost
      ? async (option: number) => owner.onChange(await chooseOption(await owner.tripId(), kind, option))
      : undefined;
  return (
    <div className={running ? `${styles.plan} ${parts.arriving}` : styles.plan}>
      <Costs plan={plan} state={stateOf("budget_agent")} bookings={owner?.bookings} />
      {owner && (
        <Bookings plan={estimated} bookings={owner.bookings} tripId={owner.tripId}
          onChange={(bookings) => owner.onChange({ bookings })} />
      )}
      {people && <GroupMembers people={people} title={tripTitle(plan.extracted_requirements)} />}
      {people?.group && <SharedCosts people={people} group={people.group} />}
      <Itinerary
        days={plan.itinerary}
        state={stateOf("itinerary_agent")}
        destination={plan.extracted_requirements?.destination}
        onEdit={owner && (async (index, day) => owner.onChange(await editDay(await owner.tripId(), index + 1, day)))}
      />
      {mapSource && !!plan.itinerary?.length && (
        // Look again whenever the places change.
        <TripMap key={JSON.stringify(plan.itinerary.map((day) => day.places))} source={mapSource} />
      )}
      <Flights plan={plan} state={stateOf("flight_agent")} choose={choose("flight")} people={people} />
      <Hotels plan={plan} state={stateOf("hotel_agent")} choose={choose("hotel")} people={people} />
      <BeforeYouGo plan={plan} state={stateOf("visa_agent", "weather_agent")} />
      {mapSource && (people || trip) && <OnTrip plan={plan} source={mapSource} people={people} />}
      {owner && (
        <Packing plan={plan} saved={owner.packing}
          save={async (items) => owner.onChange(await savePacking(await owner.tripId(), items))} />
      )}
      {people && <Photos people={people} trip={trip} />}
      {!running && <Advice plan={plan} />}
      {!running && <Offers offers={plan.deals_report?.offers} />}
    </div>
  );
}
