import { RequestForm } from "@/components/RequestForm";
import { SavedTrips } from "@/components/SavedTrips";
import { Sign } from "@/components/Sign";

import styles from "./page.module.css";

export default async function Home({ searchParams }: PageProps<"/">) {
  // Set when Google sends someone back without signing them in.
  const { signin } = await searchParams;
  return (
    <>
      <Sign title="Where do you want to go?">
        <RequestForm signin={typeof signin === "string" ? signin : undefined} />
      </Sign>

      <SavedTrips />

      <section className={styles.next}>
        <h2>What happens next</h2>
        <ol className={styles.steps}>
          <li>
            We research flights, hotels, visa rules and weather, and draft each
            day. This usually takes about a minute.
          </li>
          <li>You read the plan, then approve it or ask for changes.</li>
          <li>
            You book the parts you like yourself. We never book or charge
            anything.
          </li>
          <li>
            Planning is free. To share our free AI allowance fairly, you sign in
            with Google and can plan a few trips each day.
          </li>
        </ol>
      </section>
    </>
  );
}
