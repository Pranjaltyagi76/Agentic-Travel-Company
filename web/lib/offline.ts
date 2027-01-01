import { useEffect, useState } from "react";

import { createStore } from "./store";

// Talks to public/sw.js, which keeps plans on the device.

/** When the copy on screen was saved, if the site couldn't be reached. */
export const savedCopy = createStore<string | undefined>(undefined);

/** Goes up with every change saved to the site. */
export const changes = createStore(0);

const workers = () => (typeof navigator === "undefined" ? undefined : navigator.serviceWorker);

/** Only once built: while developing, code changes without changing its name,
    so a worker left from trying a build would keep showing old code. */
export async function startWorker() {
  try {
    if (process.env.NODE_ENV === "production") await workers()?.register("/sw.js");
    else await (await workers()?.getRegistration())?.unregister();
  } catch {
    // Private windows may refuse. The site works without it.
  }
}

/** Remove a deleted trip from the device. */
export const forgetPlan = (path: string) =>
  workers()?.getRegistration().then((found) => found?.active?.postMessage({ forget: path }), () => {});

const SETTLE_MS = 2500;

/**
 * Keep a page and what it shows on this device, again after each change.
 * True once it will open without internet. `data` starts with what the page
 * can't do without.
 */
export function useKeepOffline(page: string, data: string[]) {
  const [kept, setKept] = useState(false);
  const change = changes.use();
  const wanted = data.join(" ");

  useEffect(() => {
    let left = false;
    const timer = setTimeout(async () => {
      const worker = (await workers()?.ready)?.active;
      if (!worker || left) return;
      const files = performance.getEntriesByType("resource")
        .filter(({ name }) => name.startsWith(location.origin))
        .map(({ name }) => new URL(name).pathname);
      const { port1, port2 } = new MessageChannel();
      port1.onmessage = ({ data: done }) => !left && setKept(done);
      worker.postMessage({ keep: { page, data: wanted.split(" "), files, changed: change > 0 } }, [port2]);
    }, SETTLE_MS);
    return () => {
      left = true;
      clearTimeout(timer);
    };
  }, [page, wanted, change]);

  return kept;
}
