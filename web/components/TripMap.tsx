"use client";

import { MapPinned } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useState } from "react";

import { getMap, type PlanSource } from "@/lib/api";
import type { MapData } from "@/lib/types";

import { Button } from "./Button";
import { Part } from "./PlanParts";
import parts from "./PlanParts.module.css";
import styles from "./TripMap.module.css";

// Leaflet needs a browser, and most of its code is only needed here.
const MapView = dynamic(() => import("./MapView"), {
  ssr: false,
  loading: () => <div className={styles.frame} />,
});

const RETRIES = 4;
const RETRY_MS = 1500;

type Load =
  | { state: "loading"; data?: MapData }
  | { state: "done"; data: MapData }
  | { state: "failed" };

/** Places are looked up a few at a time: ask until we have them all. */
async function loadMap(source: PlanSource, show: (load: Load) => void, signal: { stop: boolean }) {
  try {
    for (let attempt = 0; ; attempt++) {
      const data = await getMap(source);
      if (signal.stop) return;
      if (data.complete || attempt === RETRIES) return show({ state: "done", data });
      show({ state: "loading", data });
      await new Promise((resolve) => setTimeout(resolve, RETRY_MS));
      if (signal.stop) return;
    }
  } catch {
    if (!signal.stop) show({ state: "failed" });
  }
}

export function TripMap({ source }: { source: PlanSource }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });

  useEffect(() => {
    const signal = { stop: false };
    loadMap(source, setLoad, signal);
    return () => {
      signal.stop = true;
    };
  }, [source]);

  const data = "data" in load ? load.data : undefined;
  const located = data?.days.some((day) => day.places.length);

  return (
    <Part title="Map" look={{ icon: MapPinned, line: "var(--line-itinerary)" }} state="settled" empty="">
      {load.state === "failed" ? (
        <>
          <p className={parts.quiet}>We couldn’t load the map.</p>
          <div>
            <Button look="secondary" onClick={() => {
                setLoad({ state: "loading" });
                loadMap(source, setLoad, { stop: false });
              }}>
              Try again
            </Button>
          </div>
        </>
      ) : load.state === "done" && !located ? (
        <p className={parts.quiet}>We couldn’t find this trip’s places on a map.</p>
      ) : (
        <>
          <p className={parts.quiet} role="status">
            {load.state === "loading"
              ? "Finding the places on the map…"
              : "Each number is the day you visit that place."}
          </p>
          {located && data?.center ? (
            <MapView data={data} />
          ) : (
            <div className={styles.frame} />
          )}
          {load.state === "done" && !!data?.missing.length && (
            <p className={parts.quiet}>Not on the map: {data.missing.join(", ")}.</p>
          )}
        </>
      )}
    </Part>
  );
}
