"use client";

import { WifiOff } from "lucide-react";
import { useEffect } from "react";

import { watchInstall } from "@/lib/install";
import { savedCopy, startWorker } from "@/lib/offline";

import styles from "./OfflineBar.module.css";

const moment = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** On every page: starts the offline copy, and says when it is being shown. */
export function OfflineBar() {
  const saved = savedCopy.use();
  useEffect(() => {
    void startWorker();
    return watchInstall();
  }, []);

  return (
    <div role="status">
      {saved && (
        <p className={styles.bar}>
          <WifiOff size={20} aria-hidden="true" />
          <span>
            We couldn’t reach the site, so this is the copy saved on this device on{" "}
            {moment.format(new Date(saved))}. Changes can’t be saved until we can.
          </span>
        </p>
      )}
    </div>
  );
}
