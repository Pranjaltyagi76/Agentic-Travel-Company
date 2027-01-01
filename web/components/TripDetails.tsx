import { useSyncExternalStore } from "react";

import { COUNTRIES, DEFAULT_PASSPORT } from "@/lib/countries";
import { addDays, MAX_DAYS, MAX_TRAVELLERS, today, type Details } from "@/lib/details";

import styles from "./TripDetails.module.css";

const never = () => () => {};

/** Dates, travellers and passport. Each can be left to the description. */
export function TripDetails({ details, problem, onChange }: {
  details: Details;
  problem?: { field: keyof Details; message: string };
  onChange: (change: Partial<Details>) => void;
}) {
  // The server can't know what day it is for the person.
  const now = useSyncExternalStore(never, today, () => undefined);
  const { depart_date: leave } = details;

  const field = (name: keyof Details) => ({
    id: name,
    value: details[name],
    onChange: (event: { target: { value: string } }) => onChange({ [name]: event.target.value }),
    ...(problem?.field === name && { "aria-invalid": true, "aria-describedby": "details-error" }),
  });

  return (
    <fieldset className={styles.details} aria-describedby="details-hint">
      <legend>Trip details, if you know them</legend>
      <p id="details-hint" className={styles.hint}>
        With dates, we can fill in your booking links. What you choose here
        counts over your description.
      </p>
      <div className={styles.fields}>
        <div>
          <label htmlFor="depart_date">Leaving</label>
          <input type="date" min={now} {...field("depart_date")} />
        </div>
        <div>
          <label htmlFor="return_date">Coming back</label>
          <input type="date" min={leave || now} max={leave ? addDays(leave, MAX_DAYS - 1) : undefined} {...field("return_date")} />
        </div>
        <div>
          <label htmlFor="travelers">Travellers</label>
          <input type="number" min={1} max={MAX_TRAVELLERS} inputMode="numeric" {...field("travelers")} />
        </div>
        <div>
          <label htmlFor="passport">Passport from</label>
          <select {...field("passport")}>
            <option value="">{DEFAULT_PASSPORT}</option>
            {COUNTRIES.filter((name) => name !== DEFAULT_PASSPORT).map((name) => (
              <option key={name}>{name}</option>
            ))}
          </select>
        </div>
      </div>
      {problem && (
        <p id="details-error" role="alert" className={styles.error}>
          {problem.message}
        </p>
      )}
    </fieldset>
  );
}
