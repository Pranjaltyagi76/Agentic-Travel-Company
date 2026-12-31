import { HandCoins, ShieldCheck, Timer } from "lucide-react";

import { AgentPreview } from "@/components/AgentPreview";
import { LineIcon } from "@/components/LineIcon";
import { RequestForm } from "@/components/RequestForm";
import { SavedTrips } from "@/components/SavedTrips";
import { Sign } from "@/components/Sign";

import styles from "./page.module.css";

const FACTS = [
  {
    icon: Timer,
    line: "var(--line-flight)",
    title: "Ready in about a minute",
    text: "Watch the agents work, or leave and come back to the same address.",
  },
  {
    icon: ShieldCheck,
    line: "var(--line-trunk)",
    title: "We never book or charge",
    text: "You book the parts you like yourself. Prices are estimates, so check them first.",
  },
  {
    icon: HandCoins,
    line: "var(--line-budget)",
    title: "Planning is free",
    text: "To share our free AI allowance fairly, you sign in with Google and can plan a few trips each day.",
  },
];

export default async function Home({ searchParams }: PageProps<"/">) {
  // Set when Google sends someone back without signing them in.
  const { signin } = await searchParams;
  return (
    <>
      <Sign title="Where do you want to go?">
        <RequestForm signin={typeof signin === "string" ? signin : undefined} />
      </Sign>

      <SavedTrips />

      <AgentPreview />

      <section className={styles.good} aria-labelledby="good">
        <h2 id="good">Good to know</h2>
        <ul>
          {FACTS.map(({ icon, line, title, text }) => (
            <li key={title}>
              <LineIcon look={{ icon, line }} />
              <div>
                <h3>{title}</h3>
                <p>{text}</p>
              </div>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
