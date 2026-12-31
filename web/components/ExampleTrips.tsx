import { Castle, Mountain, TreePalm } from "lucide-react";

import styles from "./ExampleTrips.module.css";

const EXAMPLES = [
  {
    icon: TreePalm,
    from: "Delhi",
    to: "Bali",
    facts: ["5 days for 2 people", "Under ₹1.5 lakh", "Beaches"],
    request: "5 days in Bali from Delhi for 2 people, under ₹1.5 lakh. We love beaches.",
  },
  {
    icon: Castle,
    from: "Mumbai",
    to: "Jaipur",
    facts: ["A long weekend", "Under ₹25,000", "Forts and street food"],
    request: "A long weekend in Jaipur from Mumbai for forts and street food, under ₹25,000",
  },
  {
    icon: Mountain,
    from: "Bengaluru",
    to: "Japan",
    facts: ["8 days for a family of 4", "₹8 lakh budget"],
    request: "8 days in Japan from Bengaluru for a family of 4, budget ₹8 lakh",
  },
];

/** Trips to start from. Choosing one writes the request, for them to change. */
export function ExampleTrips({ chosen, onChoose }: {
  chosen: string;
  onChoose: (request: string) => void;
}) {
  return (
    <div className={styles.examples}>
      <p id="examples">Or start from an example and change what you like</p>
      <ul aria-labelledby="examples">
        {EXAMPLES.map(({ icon: Icon, from, to, facts, request }) => (
          <li key={to}>
            <button
              type="button"
              className={styles.card}
              aria-pressed={chosen === request}
              onClick={() => onChoose(request)}
            >
              <span className={styles.route}>
                <span>
                  {from} <span className="sr-only">to</span>
                </span>
                <span className={styles.line} aria-hidden="true">
                  <Icon size={18} strokeWidth={2.25} />
                </span>
              </span>
              <strong>{to}</strong>
              <span className={styles.facts}>
                {facts.map((fact) => (
                  <span key={fact}>{fact}</span>
                ))}
              </span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
