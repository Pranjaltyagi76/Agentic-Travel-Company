"use client";

import "leaflet/dist/leaflet.css";

import L from "leaflet";
import { useEffect, useRef } from "react";

import type { MapData } from "@/lib/types";

import styles from "./TripMap.module.css";

const ROUTE = "#00573a";
const PIN_SIZE = 30;

export default function MapView({ data }: { data: MapData }) {
  const node = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!node.current || !data.center) return;
    const map = L.map(node.current, { scrollWheelZoom: false });
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution:
        '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      // The plan's address is its key: send OpenStreetMap only the site.
      referrerPolicy: "strict-origin",
    }).addTo(map);

    const stops = data.days.flatMap(({ day, places }) =>
      places.map((place) => ({ day, ...place, at: [place.lat, place.lon] as L.LatLngTuple })),
    );
    for (const { places } of data.days) {
      if (places.length > 1) {
        const route = places.map(({ lat, lon }) => [lat, lon] as L.LatLngTuple);
        L.polyline(route, { color: ROUTE, weight: 3, opacity: 0.8 }).addTo(map);
      }
    }
    if (stops.length) {
      map.fitBounds(stops.map((stop) => stop.at), { padding: [32, 32], maxZoom: 14, animate: false });
    } else {
      map.setView([data.center.lat, data.center.lon], 11, { animate: false });
    }

    // Places too close to tell apart share one pin, so every pin can be tapped.
    const zoom = map.getZoom();
    const pins: { point: L.Point; stops: typeof stops }[] = [];
    for (const stop of stops) {
      const point = map.project(stop.at, zoom);
      const near = pins.find((pin) => pin.point.distanceTo(point) < PIN_SIZE + 6);
      if (near) near.stops.push(stop);
      else pins.push({ point, stops: [stop] });
    }

    for (const pin of pins) {
      const days = [...new Set(pin.stops.map((stop) => stop.day))];
      const label = pin.stops.map((stop) => `Day ${stop.day}: ${stop.name}`).join("; ");
      const popup = document.createElement("span");
      // Text, never HTML: names come from the AI.
      popup.textContent = pin.stops.map((stop) => `Day ${stop.day}: ${stop.name}`).join("\n");
      popup.style.whiteSpace = "pre-line";
      const width = PIN_SIZE + 12 * (days.length - 1);
      L.marker(pin.stops[0].at, {
        title: label,
        alt: label,
        icon: L.divIcon({
          className: styles.pin,
          html: days.join("·"),
          iconSize: [width, PIN_SIZE],
          iconAnchor: [width / 2, PIN_SIZE / 2],
        }),
      })
        .bindPopup(popup)
        .addTo(map);
    }

    return () => {
      map.remove();
    };
  }, [data]);

  return (
    <div
      ref={node}
      className={styles.frame}
      role="region"
      aria-label="Map of the places in your plan. Use the arrow keys to move it."
    />
  );
}
