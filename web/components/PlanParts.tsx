import { ListChecks, LoaderCircle, Luggage } from "lucide-react";
import type { CSSProperties, ReactNode } from "react";

import { AGENTS } from "@/lib/agents";
import { DEFAULT_PASSPORT } from "@/lib/countries";
import { count, niceDate, sentence, siteOf, temperature } from "@/lib/format";
import { criticScore, findOffers } from "@/lib/progress";
import type { Offer, Plan, Weather } from "@/lib/types";

import { LineIcon, type Look } from "./LineIcon";
import styles from "./PlanParts.module.css";
import { Bone } from "./Skeleton";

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
  instead,
  skeleton,
  children,
}: {
  title: string;
  look: Look;
  state: PartState;
  /** Said when the agents finished without finding anything. */
  empty: string;
  /** Something to do about it. */
  instead?: ReactNode;
  /** The shape of what is coming, to stand in for it. */
  skeleton?: ReactNode;
  children?: ReactNode;
}) {
  const id = title.toLowerCase().replaceAll(" ", "-");
  return (
    <section className={styles.part} aria-labelledby={id} aria-busy={state !== "settled"}>
      <div className={styles.heading}>
        <LineIcon look={look} />
        <h2 id={id}>{title}</h2>
        {state === "updating" && (
          <span className={styles.updating}>
            <LoaderCircle size={16} aria-hidden="true" /> Updating…
          </span>
        )}
      </div>
      {(children && <div className={styles.content}>{children}</div>) ||
        (state === "settled" ? (
          <div>
            <p className={styles.quiet}>{empty}</p>
            {instead}
          </div>
        ) : (
          <div className={styles.placeholder}>
            <span className="sr-only">Not ready yet</span>
            {skeleton ?? (
              <>
                <Bone width="60%" />
                <Bone width="80%" />
              </>
            )}
          </div>
        ))}
    </section>
  );
}

/** Marks a number the AI guessed because the pages it read didn't give one. */
export const Estimate = () => <span className={styles.estimate}>AI estimate</span>;

/** How far to trust prices nobody has confirmed. */
export function Origin({ source, what, children }: {
  /** `source` in backend tools; older plans may not have one. */
  source?: string;
  what: string;
  children: ReactNode;
}) {
  if (source === "Dummy") {
    return (
      <p className={styles.warning}>
        No source answered, so this is a made-up example, not a real option.
        Ask for changes to try again.
      </p>
    );
  }
  return (
    <p className={styles.quiet}>
      {source === "LLM"
        ? `Rough ${what} from the AI’s general knowledge, not a search. `
        : source
          ? `Rough ${what} from a web search, not live offers. `
          : `Rough ${what}, not live offers. `}
      {children}
    </p>
  );
}

export function Bullets({ items }: { items: string[] }) {
  return (
    <ul className={styles.bullets}>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </ul>
  );
}

export function BeforeYouGo({ plan, state }: { plan: Plan; state: PartState }) {
  const passport = plan.extracted_requirements?.passport ?? DEFAULT_PASSPORT;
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
                    Written for travellers with a passport from {passport}. Rules
                    change, so confirm with the embassy.
                  </p>
                )}
              </dd>
            </div>
          )}
          {weather && (weather.temperature || weather.condition) && (
            <div>
              <dt>{WEATHER[weather.kind ?? "now"]}</dt>
              <dd>
                <strong>
                  {[weather.temperature && temperature(weather.temperature),
                    weather.condition && sentence(weather.condition)]
                    .filter(Boolean)
                    .join(", ")}
                </strong>
                {weather.travel_advice && <p>{weather.travel_advice}</p>}
                <p className={styles.quiet}>
                  <WeatherNote weather={weather} />
                </p>
              </dd>
            </div>
          )}
        </dl>
      )}
    </Part>
  );
}

const WEATHER = {
  forecast: "Weather forecast",
  usual: "Usual weather",
  estimate: "Usual weather",
  now: "Weather today",
};

/** Which days and place the weather is for, and how sure it is. */
function WeatherNote({ weather }: { weather: Weather }) {
  const { kind, place = "your destination", start, end } = weather;
  const dates = !start || !end ? "your dates"
    : start === end ? niceDate(start)
      : `${niceDate(start)} to ${niceDate(end)}`;
  switch (kind) {
    case "forecast":
      return `For ${place}, ${dates}. Forecasts change, so check again before you pack.`;
    case "usual":
      return `What ${place} was like around ${dates.replace(/ \d{4}/g, "")} in the last ${weather.years ?? 5} years. It’s too early for a forecast.`;
    case "estimate":
      return `An AI estimate for ${place}. Check a forecast before you pack.`;
    default:
      return "This is today’s weather, not a forecast for your dates.";
  }
}

/** What the reviewing agent thinks; nothing to say means nothing to show. */
export function Advice({ plan }: { plan: Plan }) {
  const { weaknesses = [], recommendations = [] } = plan.critic_report ?? {};
  const score = criticScore(plan);
  if (score === undefined && !weaknesses.length && !recommendations.length) return null;
  return (
    <Part title="Our reviewer’s notes" look={{ icon: ListChecks, line: "var(--line-trunk)" }} state="settled" empty="">
      {plan.edited && <p className={styles.quiet}>Written before this plan was changed by hand.</p>}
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
      <p className={styles.quiet}>
        We found these on the web and couldn’t confirm them. Check each offer on
        the site before you rely on it.
      </p>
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
