import { Coffee, MapPin, Moon, Sun, Sunrise, Utensils } from "lucide-react";

import { AGENTS } from "@/lib/agents";
import type { Day } from "@/lib/types";

import styles from "./Itinerary.module.css";
import { Part, type PartState } from "./PlanParts";
import { Bone } from "./Skeleton";

const TIMES = [
  { key: "breakfast", label: "Breakfast", icon: Coffee, meal: true },
  { key: "morning_activity", label: "Morning", icon: Sunrise, meal: false },
  { key: "lunch", label: "Lunch", icon: Utensils, meal: true },
  { key: "afternoon_activity", label: "Afternoon", icon: Sun, meal: false },
  { key: "dinner", label: "Dinner", icon: Moon, meal: true },
] as const;

/** The trip as one line: a kilometre stone for each day, a stop for each time. */
export function Itinerary({ days, state }: { days?: Day[]; state: PartState }) {
  return (
    <Part
      title="Day by day"
      look={AGENTS.itinerary_agent}
      state={state}
      empty="We couldn’t draft the days. Ask for changes to try again."
      skeleton={[1, 2].map((n) => (
        <div key={n} className={styles.waiting}>
          <Bone width="4.5rem" height="5.5rem" />
          <div>
            <Bone width="85%" />
            <Bone width="70%" />
            <Bone width="78%" />
          </div>
        </div>
      ))}
    >
      {!!days?.length && (
        <ol className={styles.days}>
          {days.map((day, index) => (
            <li key={index} className={styles.day}>
              <h3 className={styles.stone}>
                <span>Day</span> {day.day}
              </h3>
              <div className={styles.plan}>
                <dl className={styles.stops}>
                  {TIMES.map(({ key, label, icon: Icon, meal }) =>
                    day[key] ? (
                      <div key={key} className={meal ? styles.meal : styles.activity}>
                        <dt>
                          <span className={styles.mark} aria-hidden="true">
                            <Icon size={16} strokeWidth={2.25} />
                          </span>
                          {label}
                        </dt>
                        <dd>{day[key]}</dd>
                      </div>
                    ) : null,
                  )}
                </dl>
                {!!day.places?.length && (
                  <ul className={styles.places} aria-label={`Places on day ${day.day}`}>
                    {[...new Set(day.places)].map((place) => (
                      <li key={place}>
                        <MapPin size={14} aria-hidden="true" />
                        {place}
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </li>
          ))}
        </ol>
      )}
    </Part>
  );
}
