import { ListChecks, Luggage } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";

import { AGENTS } from "@/lib/agents";
import { count, money, sentence, siteOf, temperature } from "@/lib/format";
import { criticScore, findOffers } from "@/lib/progress";
import type { Budget, Day, Flight, Hotel, Offer, Plan } from "@/lib/types";

import { LineIcon, type Look } from "./LineIcon";
import styles from "./PlanParts.module.css";

export type PartState = "waiting" | "updating" | "settled";

/**
 * One part of the plan. Keeps its place while the agents work: a placeholder
 * at first, and the old content, marked, while it is being redone.
 */
export function Part({
  title,
  look,
  state,
  empty,
  children,
}: {
  title: string;
  look: Look;
  state: PartState;
  /** Said when the agents finished without finding anything. */
  empty: string;
  children?: ReactNode;
}) {
  const id = title.toLowerCase().replaceAll(" ", "-");
  return (
    <section className={styles.part} aria-labelledby={id} aria-busy={state !== "settled"}>
      <div className={styles.heading}>
        <LineIcon look={look} />
        <h2 id={id}>{title}</h2>
        {state === "updating" && <span className={styles.updating}>Updating…</span>}
      </div>
      {children ||
        (state === "settled" ? (
          <p className={styles.quiet}>{empty}</p>
        ) : (
          <div className={styles.placeholder}>
            <span className="sr-only">Not ready yet</span>
          </div>
        ))}
    </section>
  );
}

function Estimated({ children }: { children: ReactNode }) {
  return <p className={styles.quiet}>{children}</p>;
}

export function Costs({ budget, state }: { budget?: Budget; state: PartState }) {
  const total = budget?.estimated_trip_cost;
  if (!budget || !total) {
    return <Part title="Cost" look={AGENTS.budget_agent} state={state} empty="We couldn’t estimate the cost of this trip." />;
  }
  const limit = budget.user_budget ?? 0;
  const left = limit - total;
  const rows = [
    ["Flights", budget.flight_cost],
    ["Hotel", budget.hotel_cost],
    ["Food", budget.food_cost],
    ["Local transport", budget.transport_cost],
    ["Activities", budget.activities_cost],
  ] as const;

  return (
    <Part title="Cost" look={AGENTS.budget_agent} state={state} empty="">
      <p className={styles.total}>
        <strong>{money(total)}</strong> estimated for the whole trip
      </p>
      {limit > 0 && (
        <p className={left < 0 ? styles.over : styles.under}>
          {left < 0
            ? `${money(-left)} over your ${money(limit)} budget`
            : left === 0
              ? `Exactly your ${money(limit)} budget`
              : `${money(left)} under your ${money(limit)} budget`}
        </p>
      )}
      <dl className={styles.costs}>
        {rows.map(([label, amount]) =>
          amount ? (
            <div
              key={label}
              style={{ "--share": Math.min(1, amount / total) } as CSSProperties}
            >
              <dt>{label}</dt>
              <dd>{money(amount)}</dd>
            </div>
          ) : null,
        )}
      </dl>
      {budget.budget_reason && <p>{budget.budget_reason}</p>}
      {left < 0 && !!budget.optimization_suggestions?.length && (
        <>
          <h3>Ways to spend less</h3>
          <Bullets items={budget.optimization_suggestions} />
        </>
      )}
    </Part>
  );
}

function Bullets({ items }: { items: string[] }) {
  return (
    <ul className={styles.bullets}>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

const TIMES = [
  ["Breakfast", "breakfast"],
  ["Morning", "morning_activity"],
  ["Lunch", "lunch"],
  ["Afternoon", "afternoon_activity"],
  ["Dinner", "dinner"],
] as const;

export function Itinerary({ days, state }: { days?: Day[]; state: PartState }) {
  return (
    <Part
      title="Day by day"
      look={AGENTS.itinerary_agent}
      state={state}
      empty="We couldn’t draft the days. Ask for changes to try again."
    >
      {!!days?.length && (
        <ol className={styles.days}>
          {days.map((day, index) => (
            <li key={index} className={styles.day}>
              <h3 className={styles.stone}>
                <span>Day</span> {day.day}
              </h3>
              <dl className={styles.times}>
                {TIMES.map(([label, key]) =>
                  day[key] ? (
                    <div key={key}>
                      <dt>{label}</dt>
                      <dd>{day[key]}</dd>
                    </div>
                  ) : null,
                )}
              </dl>
            </li>
          ))}
        </ol>
      )}
    </Part>
  );
}

const price = (amount: number, suffix = "") =>
  amount > 0 ? money(amount) + suffix : "Price not found";

export function Flights({ flights, verified, state }: {
  flights?: Flight[];
  verified?: boolean;
  state: PartState;
}) {
  return (
    <Part
      title="Flights"
      look={AGENTS.flight_agent}
      state={state}
      empty="We didn’t find any flights. Try an airline or booking site."
    >
      {!!flights?.length && (
        <>
          {!verified && (
            <Estimated>
              Rough fares from a web search, not live offers. Check the airline
              for times and the current fare.
            </Estimated>
          )}
          <ul className={styles.options}>
            {flights.map((flight, index) => (
              <li key={index}>
                <div>
                  <strong>{flight.airline}</strong>
                  <span>
                    {flight.departure} to {flight.arrival}
                  </span>
                </div>
                <span className={styles.price}>{price(flight.estimated_price)}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Part>
  );
}

export function Hotels({ hotels, verified, state }: {
  hotels?: Hotel[];
  verified?: boolean;
  state: PartState;
}) {
  return (
    <Part
      title="Hotels"
      look={AGENTS.hotel_agent}
      state={state}
      empty="We didn’t find any hotels. Try a booking site."
    >
      {!!hotels?.length && (
        <>
          {!verified && (
            <Estimated>
              Rough prices from a web search. We haven’t checked whether rooms
              are free.
            </Estimated>
          )}
          <ul className={styles.options}>
            {hotels.map((hotel, index) => (
              <li key={index}>
                <div>
                  <strong>{hotel.hotel_name}</strong>
                  <span>
                    {[hotel.location, hotel.rating > 0 && `Rated ${hotel.rating} out of 5`]
                      .filter(Boolean)
                      .join(" · ")}
                  </span>
                </div>
                <span className={styles.price}>{price(hotel.price_per_night, " a night")}</span>
              </li>
            ))}
          </ul>
        </>
      )}
    </Part>
  );
}

export function BeforeYouGo({ plan, state }: { plan: Plan; state: PartState }) {
  const { visa_report: visa, weather_report: weather } = plan;
  return (
    <Part
      title="Before you go"
      look={{ icon: Luggage, line: "var(--line-visa)" }}
      state={state}
      empty="We couldn’t check visa rules or weather for this trip."
    >
      {(visa || weather) && (
        <dl className={styles.facts}>
          {visa && (
            <div>
              <dt>Visa</dt>
              <dd>
                <strong>
                  {visa.visa_required
                    ? ["Needed", visa.visa_type].filter(Boolean).join(": ")
                    : "Not needed"}
                </strong>
                {visa.visa_required && !!visa.processing_days && (
                  <p>Allow {count(visa.processing_days, "day")} for processing.</p>
                )}
                {visa.remarks && <p>{visa.remarks}</p>}
                {visa.visa_required && (
                  <p className={styles.quiet}>
                    Written for Indian passport holders. Rules change, so
                    confirm with the embassy.
                  </p>
                )}
              </dd>
            </div>
          )}
          {weather && (weather.temperature || weather.condition) && (
            <div>
              <dt>Weather today</dt>
              <dd>
                <strong>
                  {[weather.temperature && temperature(weather.temperature),
                    weather.condition && sentence(weather.condition)]
                    .filter(Boolean)
                    .join(", ")}
                </strong>
                {weather.travel_advice && <p>{weather.travel_advice}</p>}
                <p className={styles.quiet}>
                  This is today’s weather, not a forecast for your dates.
                </p>
              </dd>
            </div>
          )}
        </dl>
      )}
    </Part>
  );
}

/** What the reviewing agent thinks; nothing to say means nothing to show. */
export function Advice({ plan }: { plan: Plan }) {
  const { weaknesses = [], recommendations = [] } = plan.critic_report ?? {};
  const score = criticScore(plan);
  if (score === undefined && !weaknesses.length && !recommendations.length) return null;
  return (
    <Part title="Our reviewer’s notes" look={{ icon: ListChecks, line: "var(--line-trunk)" }} state="settled" empty="">
      {score !== undefined && (
        <div className={styles.score}>
          <p>
            <strong>{score}</strong> out of 100 for how well the plan fits your request
          </p>
          <div className={styles.meter} style={{ "--share": score / 100 } as CSSProperties} />
        </div>
      )}
      {!!weaknesses.length && (
        <>
          <h3>Weak points</h3>
          <Bullets items={weaknesses} />
        </>
      )}
      {!!recommendations.length && (
        <>
          <h3>Suggestions</h3>
          <Bullets items={recommendations} />
        </>
      )}
    </Part>
  );
}

export function Offers({ offers }: { offers?: Offer[] }) {
  const found = findOffers(offers);
  if (!found.length) return null;
  return (
    <Part title="Offers we found" look={AGENTS.deals_agent} state="settled" empty="">
      <Estimated>
        We found these on the web and couldn’t confirm them. Check each offer on
        the site before you rely on it.
      </Estimated>
      <ul className={styles.options}>
        {found.map((offer) => (
          <li key={offer.url + offer.title}>
            <div>
              <strong>
                <a href={offer.url} target="_blank" rel="noopener noreferrer nofollow">
                  {[offer.platform, offer.title].filter(Boolean).join(": ")}
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
              </strong>
              <span>
                {[
                  offer.coupon && `Code ${offer.coupon}`,
                  offer.expiry && `Ends ${offer.expiry}`,
                  siteOf(offer.url),
                ]
                  .filter(Boolean)
                  .join(" · ")}
              </span>
            </div>
          </li>
        ))}
      </ul>
    </Part>
  );
}
