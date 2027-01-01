"use client";

import { CircleCheck, Hotel, Luggage, Plane } from "lucide-react";
import { useEffect, useRef, useState, type FormEvent } from "react";

import { ApiError, book, unbook } from "@/lib/api";
import { flightInTotal, hotelInTotal } from "@/lib/costs";
import { money } from "@/lib/format";
import type { Bookings as Booked, BookingKind, Plan } from "@/lib/types";

import styles from "./Bookings.module.css";
import { Button } from "./Button";
import { Part } from "./PlanParts";

const KINDS = {
  flight: { label: "Flights", icon: Plane, field: "Airline" },
  hotel: { label: "Hotel", icon: Hotel, field: "Hotel name" },
} as const;

type Props = {
  plan: Plan;
  bookings: Booked;
  /** The saved trip to keep bookings with, saving the plan first if needed. */
  tripId: () => Promise<string>;
  onChange: (bookings: Booked) => unknown;
};

/** What the traveller has booked themselves, and what they really paid. */
export function Bookings({ plan, bookings, tripId, onChange }: Props) {
  return (
    <Part title="Your bookings" look={{ icon: Luggage, line: "var(--line-trunk)" }} state="settled" empty="">
      <p>
        Book on the airline’s or hotel’s site, then note what you paid here. Your
        trip cost updates to match. Only you can see this.
      </p>
      <ul className={styles.rows}>
        {(["flight", "hotel"] as const).map((kind) => (
          <Row key={kind} kind={kind} plan={plan} bookings={bookings} tripId={tripId} onChange={onChange} />
        ))}
      </ul>
    </Part>
  );
}

function suggestion(kind: BookingKind, plan: Plan) {
  const name = kind === "flight"
    ? plan.flight_options?.[flightInTotal(plan)]?.airline
    : plan.hotel_options?.[hotelInTotal(plan)]?.hotel_name;
  const made = (kind === "flight" ? plan.flight_source : plan.hotel_source) === "Dummy";
  return made || name === "Unknown" ? "" : (name ?? "");
}

function Row({ kind, plan, bookings, tripId, onChange }: Props & { kind: BookingKind }) {
  const { label, icon: Icon, field } = KINDS[kind];
  const booking = bookings[kind];
  const estimate = plan.budget_report?.[`${kind}_cost`];
  const [editing, setEditing] = useState(false);
  const [name, setName] = useState("");
  const [paid, setPaid] = useState("");
  const [busy, setBusy] = useState<"save" | "remove" | false>(false);
  const [problem, setProblem] = useState<{ at: "name" | "paid" | "form"; message: string }>();
  const nameField = useRef<HTMLInputElement>(null);
  const paidField = useRef<HTMLInputElement>(null);
  const opener = useRef<HTMLButtonElement>(null);
  const wasEditing = useRef(false);

  // The form and the button that opens it replace each other: keep focus here.
  useEffect(() => {
    if (editing) nameField.current?.focus();
    else if (wasEditing.current) opener.current?.focus();
    wasEditing.current = editing;
  }, [editing]);

  function open() {
    setName(booking?.name ?? suggestion(kind, plan));
    setPaid(booking ? String(booking.paid) : "");
    setProblem(undefined);
    setEditing(true);
  }

  async function send(action: "save" | "remove", work: (id: string) => Promise<Booked>) {
    if (busy) return;
    setBusy(action);
    setProblem(undefined);
    try {
      await onChange(await work(await tripId()));
      setEditing(false);
    } catch (error) {
      setProblem({
        at: "form",
        message: error instanceof ApiError && error.status === 401
          ? "Your sign-in has ended. Reload the page to sign in again."
          : "That didn’t go through. Check your connection and try again.",
      });
    } finally {
      setBusy(false);
    }
  }

  function save(event: FormEvent) {
    event.preventDefault();
    const amount = Math.round(Number(paid.replace(/[₹,\s]/g, "")));
    if (!name.trim()) {
      setProblem({ at: "name", message: `Enter the ${field.toLowerCase()}.` });
      nameField.current?.focus();
    } else if (!(amount >= 1 && amount <= 100_000_000)) {
      setProblem({ at: "paid", message: "Enter what you paid in rupees, like 31,000." });
      paidField.current?.focus();
    } else {
      void send("save", (id) => book(id, kind, { name: name.trim(), paid: amount }));
    }
  }

  const ids = { name: `${kind}-name`, paid: `${kind}-paid`, problem: `${kind}-problem`, hint: `${kind}-hint` };
  const wrong = (at: "name" | "paid") =>
    problem?.at === at && { "aria-invalid": true, "aria-describedby": ids.problem };
  const message = problem && (
    <p id={ids.problem} role="alert" className={styles.error}>
      {problem.message}
    </p>
  );

  return (
    <li className={styles.row}>
      <div className={styles.summary}>
        <Icon size={20} aria-hidden="true" />
        <div>
          <h3>{label}</h3>
          {booking ? (
            <p className={styles.booked}>
              <CircleCheck size={16} aria-hidden="true" />
              <span>
                Booked: {booking.name}, {money(booking.paid)}
                {!!estimate && <Difference paid={booking.paid} estimate={estimate} />}
              </span>
            </p>
          ) : (
            <p className={styles.quiet}>Not booked yet{!!estimate && `, estimated ${money(estimate)}`}</p>
          )}
        </div>
        {!editing && (
          <Button ref={opener} look="secondary" onClick={open}>
            {booking ? "Edit" : "Mark as booked"}
            <span className="sr-only">: {label.toLowerCase()}</span>
          </Button>
        )}
      </div>
      {editing && (
        <form className={styles.form} onSubmit={save} noValidate aria-label={`${label} booking`}>
          <div className={styles.field}>
            <label htmlFor={ids.name}>{field}</label>
            <input id={ids.name} ref={nameField} maxLength={120} autoComplete="off" value={name}
              onChange={(event) => setName(event.target.value)} {...wrong("name")} />
          </div>
          <div className={styles.field}>
            <label htmlFor={ids.paid}>Total you paid, in ₹</label>
            <input id={ids.paid} ref={paidField} inputMode="numeric" autoComplete="off" value={paid}
              aria-describedby={ids.hint} onChange={(event) => setPaid(event.target.value)} {...wrong("paid")} />
            <p id={ids.hint} className={styles.quiet}>
              {kind === "flight" ? "For everyone, both ways" : "For the whole stay, all rooms"}
            </p>
          </div>
          {message}
          <div className={styles.buttons}>
            <Button type="submit" busy={busy === "save" && "Saving…"}>Save booking</Button>
            {!busy && <Button look="secondary" onClick={() => setEditing(false)}>Cancel</Button>}
            {booking && busy !== "save" && (
              <Button look="secondary" busy={busy === "remove" && "Removing…"}
                onClick={() => send("remove", (id) => unbook(id, kind))}>
                Remove booking
              </Button>
            )}
          </div>
        </form>
      )}
    </li>
  );
}

function Difference({ paid, estimate }: { paid: number; estimate: number }) {
  if (paid === estimate) return ", as estimated";
  return `, ${money(Math.abs(paid - estimate))} ${paid < estimate ? "less" : "more"} than estimated`;
}
