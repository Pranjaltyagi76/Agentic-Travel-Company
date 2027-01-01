"use client";

import { BellRing, CircleCheck, Download, Smartphone } from "lucide-react";
import { useEffect, useState } from "react";

import { remind, saveProblem, stopReminding } from "@/lib/api";
import type { PlanSource } from "@/lib/api";
import { tripDates } from "@/lib/costs";
import { today } from "@/lib/details";
import { installPrompt, isApplePhone, isInstalled } from "@/lib/install";
import { useKeepOffline } from "@/lib/offline";
import { canPush, currentPush, startPush } from "@/lib/push";
import type { Plan } from "@/lib/types";

import { Button } from "./Button";
import styles from "./OnTrip.module.css";
import type { People } from "./PlanBody";
import { Part } from "./PlanParts";

/** Having the plan at hand while travelling: offline, installed, reminders. */
export function OnTrip({ plan, source, people }: { plan: Plan; source: PlanSource; people?: People }) {
  const page = source.replace("/runs/", "/plan/").replace("/trips/", "/trip/");
  const kept = useKeepOffline(page, [`/api${source}`, `/api${source}/map`]);
  const prompt = installPrompt.use();
  // What this browser is, known only once the page runs in it.
  const [device, setDevice] = useState<{ apple: boolean; installed: boolean; push: boolean }>();
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect -- The server can't know this.
    setDevice({ apple: isApplePhone(), installed: isInstalled(), push: canPush() });
  }, []);

  const back = tripDates(plan.extracted_requirements)?.back;
  const reminders = !!people && !!back && back >= today();
  const install = device && !device.installed && (prompt || device.apple);
  if (!device || (!kept && !install && !reminders)) return null;

  return (
    <Part title="On your trip" look={{ icon: Smartphone, line: "var(--line-weather)" }} state="settled" empty="">
      <ul className={styles.rows}>
        {kept && (
          <li>
            <div>
              <h3>Works without internet</h3>
              <p className={styles.done}>
                <CircleCheck size={18} aria-hidden="true" />
                Saved on this device
              </p>
              <p className={styles.quiet}>
                Open this page here again even when you’re offline. The map’s
                pictures still need internet. Signing out removes the copy.
              </p>
            </div>
          </li>
        )}
        {install && (
          <li>
            <div>
              <h3>Keep it on your home screen</h3>
              <p className={styles.quiet}>
                {prompt
                  ? "Open your trips like an app. It takes almost no space."
                  : "Tap Share in your browser, then “Add to Home Screen”."}
              </p>
            </div>
            {prompt && (
              <Button look="secondary" onClick={async () => {
                await prompt.prompt();
                installPrompt.set(undefined); // It can only be used once.
              }}>
                <Download size={20} aria-hidden="true" />
                Install
              </Button>
            )}
          </li>
        )}
        {reminders && <Reminders people={people} device={device} />}
      </ul>
    </Part>
  );
}

function Reminders({ people, device }: { people: People; device: { apple: boolean; installed: boolean; push: boolean } }) {
  const [here, setHere] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const wanted = !!people.reminders;
  const on = wanted && here;

  useEffect(() => {
    currentPush().then((found) => setHere(!!found), () => {});
  }, []);

  async function turn(next: boolean) {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      if (next) {
        const subscription = await startPush();
        if (!subscription) {
          setError("Notifications are blocked for this site. Allow them in your browser’s settings, then try again.");
          return;
        }
        const answer = await remind(await people.tripId(), subscription.toJSON());
        setHere(true);
        await people.onChange(answer);
      } else {
        await people.onChange(await stopReminding(await people.tripId()));
      }
    } catch (problem) {
      // The browser itself may refuse, as some do in private windows.
      setError(problem instanceof DOMException ? "This browser couldn’t turn on notifications." : saveProblem(problem));
    } finally {
      setBusy(false);
    }
  }

  return (
    <li>
      <div>
        <h3>Reminders</h3>
        {on && (
          <p className={styles.done}>
            <CircleCheck size={18} aria-hidden="true" />
            On for this device
          </p>
        )}
        <p className={styles.quiet}>
          A notification a week before, the day before, and each morning of the
          trip with that day’s plan, at about 7 am India time.
          {wanted && !here && device.push && " They’re on for another device of yours."}
        </p>
        {!device.push && (
          <p className={styles.quiet}>
            {device.apple && !device.installed
              ? "On an iPhone or iPad, add the site to your home screen first, then open it from there."
              : "This browser can’t show them."}
          </p>
        )}
        {error && <p role="alert" className={styles.error}>{error}</p>}
      </div>
      {device.push && (
        <div className={styles.buttons}>
          {!on && (
            <Button look="secondary" busy={busy && "Turning on…"} onClick={() => turn(true)}>
              <BellRing size={20} aria-hidden="true" />
              Turn on reminders
            </Button>
          )}
          {wanted && !(busy && !on) && (
            <Button look="secondary" busy={busy && "Turning off…"} onClick={() => turn(false)}>
              Turn off{!here && " everywhere"}
            </Button>
          )}
        </div>
      )}
    </li>
  );
}
