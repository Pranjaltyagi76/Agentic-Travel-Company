import { Bus, Hotel, Plane, Ticket, Utensils } from "lucide-react";
import type { CSSProperties } from "react";

import { AGENTS } from "@/lib/agents";
import { costBar, party } from "@/lib/costs";
import { count, money } from "@/lib/format";
import type { Bookings, Plan } from "@/lib/types";

import styles from "./Costs.module.css";
import { Bullets, Part, type PartState } from "./PlanParts";
import { Bone } from "./Skeleton";

const LINES = {
  flights: { label: "Flights", icon: Plane },
  hotel: { label: "Hotel", icon: Hotel },
  food: { label: "Food", icon: Utensils },
  transport: { label: "Local transport", icon: Bus },
  activities: { label: "Activities", icon: Ticket },
};

const paint = (id: keyof typeof LINES, share = 0) =>
  ({ "--cost": `var(--cost-${id})`, "--share": share }) as CSSProperties;

/** `plan` already has what was paid in its costs; `bookings` says where. */
export function Costs({ plan, state, bookings = {} }: { plan: Plan; state: PartState; bookings?: Bookings }) {
  const budget = plan.budget_report;
  const total = budget?.estimated_trip_cost;
  const part = {
    title: "Cost",
    look: AGENTS.budget_agent,
    state,
    empty: "We couldn’t estimate the cost of this trip.",
    skeleton: (
      <>
        <Bone width="11rem" height="2.75rem" />
        <Bone height="1.25rem" />
        <Bone width="70%" />
        <Bone width="55%" />
      </>
    ),
  };
  if (!budget || !total) return <Part {...part} />;

  const limit = budget.user_budget ?? 0;
  const left = limit - total;
  const { travellers } = party(plan.extracted_requirements);
  const bar = costBar(budget);
  const isPaid = (id: string) => (id === "flights" && !!bookings.flight) || (id === "hotel" && !!bookings.hotel);
  const somePaid = !!bookings.flight || !!bookings.hotel;

  return (
    <Part {...part}>
      <div className={styles.top}>
        <p className={styles.total}>
          <strong>{money(total)}</strong> estimated for the whole trip
          {travellers > 1 && `, about ${money(Math.round(total / travellers))} each`}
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
      </div>

      {!!bar.lines.length && (
        <>
          {/* The list below says the same in words. */}
          <div className={styles.chart} aria-hidden="true">
            <div className={styles.bar}>
              {bar.lines.map(({ id, share }) => (
                <span key={id} style={paint(id, share)} />
              ))}
            </div>
            {bar.limit !== undefined && (
              <span className={styles.limit} style={{ "--at": bar.limit } as CSSProperties}>
                <span>Your budget</span>
              </span>
            )}
          </div>
          <dl className={styles.lines}>
            {bar.lines.map(({ id, amount, percent }) => {
              const { label, icon: Icon } = LINES[id];
              return (
                <div key={id} style={paint(id)}>
                  <dt>
                    <span className={styles.key}>
                      <Icon size={16} strokeWidth={2.25} aria-hidden="true" />
                    </span>
                    {label}
                    {isPaid(id) && <span className={styles.paid}>Paid</span>}
                  </dt>
                  <dd className={styles.percent}>{percent < 1 ? "Under 1%" : `${percent}%`}</dd>
                  <dd className={styles.amount}>{money(amount)}</dd>
                </div>
              );
            })}
          </dl>
        </>
      )}

      {somePaid ? (
        <p className={styles.reason}>
          “Paid” marks what you’ve booked. Everything else is still an estimate.
        </p>
      ) : (
        budget.budget_reason && <p className={styles.reason}>{budget.budget_reason}</p>
      )}
      {left < 0 && limit > 0 && !!budget.optimization_suggestions?.length && (
        <div className={styles.savings}>
          <h3>{count(budget.optimization_suggestions.length, "way", "ways")} to spend less</h3>
          <Bullets items={budget.optimization_suggestions} />
        </div>
      )}
    </Part>
  );
}
