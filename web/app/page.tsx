import { RequestForm } from "@/components/RequestForm";
import { SavedTrips } from "@/components/SavedTrips";
import { Sign } from "@/components/Sign";

import styles from "./page.module.css";

export default function Home() {
  return (
    <>
      <Sign title="Where do you want to go?">
        <RequestForm />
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
        </ol>
      </section>
    </>
  );
}
