import { MapPin, Star } from "lucide-react";
import type { CSSProperties } from "react";

import { AGENTS } from "@/lib/agents";
import { bookableDates, hotelsUrl } from "@/lib/booking";
import { hotelInTotal, party, stayCost } from "@/lib/costs";
import { count, money } from "@/lib/format";
import type { Plan } from "@/lib/types";

import { Choice } from "./Choice";
import { ChooseDates } from "./Flights";
import styles from "./Hotels.module.css";
import type { People } from "./PlanBody";
import { Estimate, Origin, Part, type PartState } from "./PlanParts";
import { SiteLink } from "./SiteLink";
import { Bone } from "./Skeleton";
import { Votes } from "./Votes";

export function Hotels({ plan, state, choose, people }: {
  plan: Plan;
  state: PartState;
  /** For the owner, until they book one: use this option in the total. */
  choose?: (option: number) => Promise<unknown>;
  people?: People;
}) {
  const { hotel_options: hotels, extracted_requirements: trip } = plan;
  const { nights, rooms } = party(trip);
  const chosen = hotelInTotal(plan);
  const settled = state === "settled";
  // When everything is an estimate, the line above the hotels already says so.
  const estimates = plan.hotel_source !== "LLM" && hotels?.some(
    (hotel) => (hotel.price_estimated && hotel.price_per_night > 0) || (hotel.rating_estimated && hotel.rating > 0),
  );
  return (
    <Part
      title="Hotels"
      look={AGENTS.hotel_agent}
      state={state}
      empty="We didn’t find any hotels."
      instead={<SiteLink href={hotelsUrl(trip)}>Search on Booking.com</SiteLink>}
      skeleton={
        <div className={styles.cards}>
          {[1, 2, 3].map((n) => (
            <Bone key={n} height="13rem" />
          ))}
        </div>
      }
    >
      {!!hotels?.length && (
        <>
          {!plan.hotel_verified && (
            <Origin source={plan.hotel_source} what="prices and ratings">
              {estimates && "“AI estimate” marks what the pages we found didn’t give. "}
              We haven’t checked whether rooms are free.
            </Origin>
          )}
          <ul className={styles.cards}>
            {hotels.map((hotel, index) => {
              const stay = stayCost(hotel.price_per_night, trip);
              return (
                <li key={index} className={styles.card}>
                  <div className={styles.about}>
                    <h3>{hotel.hotel_name}</h3>
                    {hotel.location && (
                      <p className={styles.place}>
                        <MapPin size={16} aria-hidden="true" />
                        {hotel.location}
                      </p>
                    )}
                    {hotel.rating > 0 ? <Rating of={hotel.rating} estimated={hotel.rating_estimated} /> : <p className={styles.small}>No rating found</p>}
                    {people && settled && plan.hotel_source !== "Dummy" && (
                      <Votes people={people} kind="hotel" option={index} about={hotel.hotel_name} />
                    )}
                  </div>
                  <div className={styles.price}>
                    {hotel.price_per_night > 0 ? (
                      <p>
                        <strong>{money(hotel.price_per_night)}</strong> a night{" "}
                        {hotel.price_estimated && <Estimate />}
                      </p>
                    ) : (
                      <p>Price not found</p>
                    )}
                    {!!stay && !!nights && (
                      <p className={styles.small}>
                        {money(stay)} for {count(nights, "night")}
                        {rooms > 1 && `, ${count(rooms, "room")}`}
                      </p>
                    )}
                    <Choice chosen={index === chosen} about={hotel.hotel_name} className={styles.chosen}
                    pick={settled && choose && !!stay ? () => choose(index) : undefined} />
                    {settled && plan.hotel_source !== "Dummy" && (
                      <SiteLink href={hotelsUrl(trip, hotel.hotel_name)} about={hotel.hotel_name}>
                        Check on Booking.com
                      </SiteLink>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
          {settled && (
            <div>
              <SiteLink href={hotelsUrl(trip)}>See all hotels on Booking.com</SiteLink>
              {!bookableDates(trip ?? {}) && <ChooseDates />}
            </div>
          )}
        </>
      )}
    </Part>
  );
}

function Rating({ of: rating, estimated }: { of: number; estimated?: boolean }) {
  const row = [1, 2, 3, 4, 5].map((n) => <Star key={n} size={16} fill="currentColor" strokeWidth={0} />);
  return (
    <p className={styles.rating}>
      <span className={styles.stars} style={{ "--share": rating / 5 } as CSSProperties} aria-hidden="true">
        <span>{row}</span>
        <span>{row}</span>
      </span>
      {rating} out of 5
      {estimated && <Estimate />}
    </p>
  );
}
