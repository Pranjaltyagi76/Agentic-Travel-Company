"use client";

import { Coffee, MapPin, Moon, PencilLine, Sun, Sunrise, Utensils } from "lucide-react";

import { useEffect, useRef, useState } from "react";

import { AGENTS } from "@/lib/agents";
import { directionsUrl } from "@/lib/booking";
import type { Day } from "@/lib/types";

import { Button } from "./Button";
import { EditDay } from "./EditDay";
import styles from "./Itinerary.module.css";
import { Part, type PartState } from "./PlanParts";
import { SiteLink } from "./SiteLink";
import { Bone } from "./Skeleton";

const TIMES = [
  { key: "breakfast", label: "Breakfast", icon: Coffee, meal: true },
  { key: "morning_activity", label: "Morning", icon: Sunrise, meal: false },
  { key: "lunch", label: "Lunch", icon: Utensils, meal: true },
  { key: "afternoon_activity", label: "Afternoon", icon: Sun, meal: false },
  { key: "dinner", label: "Dinner", icon: Moon, meal: true },
] as const;

/** The trip as one line: a kilometre stone for each day, a stop for each time. */
export function Itinerary({ days, state, destination, onEdit }: {
  days?: Day[];
  state: PartState;
  destination?: string;
  /** For the owner: save a day they changed, by its position. */
  onEdit?: (index: number, day: Day) => Promise<unknown>;
}) {
  const settled = state === "settled";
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
            <DayRow key={index} day={day} destination={settled ? destination : undefined}
              onEdit={settled && onEdit ? (changed) => onEdit(index, changed) : undefined} />
          ))}
        </ol>
      )}
    </Part>
  );
}

function DayRow({ day, destination, onEdit }: {
  day: Day;
  destination?: string;
  onEdit?: (day: Day) => Promise<unknown>;
}) {
  const [editing, setEditing] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);

  // The form and the button that opens it replace each other: keep focus here.
  useEffect(() => {
    if (!editing && wasEditing.current) opener.current?.focus();
    wasEditing.current = editing;
  }, [editing]);

  return (
    <li className={styles.day}>
      <h3 className={styles.stone}>
        <span>Day</span> {day.day}
      </h3>
      {editing && onEdit ? (
        <EditDay day={day} onSave={onEdit} onClose={() => setEditing(false)} />
      ) : (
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
          {(!!onEdit || (!!destination && !!day.places?.length)) && (
            <div className={styles.tools}>
              {destination !== undefined && (
                <SiteLink href={directionsUrl(day.places ?? [], destination)} about={`day ${day.day}`}>
                  Directions
                </SiteLink>
              )}
              {onEdit && (
                <Button ref={opener} look="secondary" onClick={() => setEditing(true)}>
                  <PencilLine size={18} aria-hidden="true" />
                  Edit day {day.day}
                </Button>
              )}
            </div>
          )}
        </div>
      )}
    </li>
  );
}
