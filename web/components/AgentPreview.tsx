"use client";

import { Pause, Play, RotateCcw } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { AGENTS, RESEARCH, type AgentId } from "@/lib/agents";
import type { StationStatus, Stations } from "@/lib/progress";

import type { Stop } from "./agentTracks";
import styles from "./AgentPreview.module.css";
import { Button } from "./Button";
import { MetroMap } from "./MetroMap";

const STEPS = [
  { title: "We read your request", text: "The Planner works out where, when and for how much. Memory adds what we know from your past trips." },
  { title: "Seven agents research", text: "They work side by side on flights, hotels, visas, weather, costs, offers and each day." },
  { title: "Two more check the plan", text: "The Supervisor checks every part arrived. The Critic scores the plan and points out what’s weak." },
  { title: "You decide", text: "Approve the plan, or say what to change. A change goes back to only the agents it affects." },
];

/** One moment of the preview: the step it belongs to and who is at work. */
type Beat = { step: number; ms: number; working: Stop[] };

/** The order the research finishes in; made up, as it differs every time. */
const FINISH: AgentId[] = [
  "weather_agent", "visa_agent", "budget_agent", "flight_agent", "hotel_agent", "deals_agent",
];

const BEATS: Beat[] = [
  { step: 0, ms: 1000, working: ["memory_agent"] },
  { step: 0, ms: 1400, working: ["planner_agent"] },
  { step: 1, ms: 1400, working: [...RESEARCH] },
  ...FINISH.map((_, n) => ({
    step: 1,
    ms: 550,
    working: RESEARCH.filter((agent) => !FINISH.slice(0, n + 1).includes(agent)),
  })),
  { step: 2, ms: 1500, working: ["supervisor_agent"] },
  { step: 2, ms: 1500, working: ["critic_agent"] },
  { step: 3, ms: 3500, working: ["you", "revision_agent"] },
];

/** Where a stop stands at a beat. After the last beat every line is lit. */
function statusAt(stop: Stop, beat: number): StationStatus {
  if (BEATS[beat]?.working.includes(stop)) return "working";
  if (stop === "revision_agent") return "idle";
  return BEATS.slice(0, beat).some(({ working }) => working.includes(stop)) ? "done" : "waiting";
}

/** How the agents work together, played once when it scrolls into view. */
export function AgentPreview() {
  const map = useRef<HTMLDivElement>(null);
  const [beat, setBeat] = useState(BEATS.length);
  const [playing, setPlaying] = useState(false);
  const [visible, setVisible] = useState(false);
  const finished = beat === BEATS.length;

  useEffect(() => {
    if (!map.current || !("IntersectionObserver" in window)) return;
    let played = matchMedia("(prefers-reduced-motion: reduce)").matches;
    const observer = new IntersectionObserver(
      ([{ isIntersecting }]) => {
        setVisible(isIntersecting);
        if (!isIntersecting || played) return;
        played = true;
        setBeat(0);
        setPlaying(true);
      },
      { threshold: 0.3 },
    );
    observer.observe(map.current);
    return () => observer.disconnect();
  }, []);

  useEffect(() => {
    if (!playing || !visible) return;
    const timer = setTimeout(() => {
      setBeat(beat + 1);
      if (beat + 1 === BEATS.length) setPlaying(false);
    }, BEATS[beat].ms);
    return () => clearTimeout(timer);
  }, [beat, playing, visible]);

  function toggle() {
    if (finished) setBeat(0);
    setVisible(true); // They can see the button, so let it play.
    setPlaying(!playing);
  }

  const all = Object.fromEntries(
    (Object.keys(AGENTS) as AgentId[]).map((id) => [
      id, { status: statusAt(id, beat), note: AGENTS[id].role },
    ]),
  ) as Stations;
  const step = BEATS[beat]?.step;

  return (
    <section className={styles.preview} aria-labelledby="how">
      <div className={styles.top}>
        <h2 id="how">How our agents plan your trip</h2>
        <Button look="secondary" onClick={toggle}>
          {playing ? <Pause size={18} aria-hidden="true" />
            : finished ? <RotateCcw size={18} aria-hidden="true" />
            : <Play size={18} aria-hidden="true" />}
          {playing ? "Pause" : finished ? "Play again" : "Play"}
        </Button>
      </div>

      <div className={styles.body} data-paused={!playing && !finished ? "" : undefined}>
        <div ref={map}>
          {/* On phones the steps are below the map, out of sight. */}
          <p className={styles.now} aria-hidden="true">
            {step === undefined ? "Every plan goes through these stops" : `${step + 1}. ${STEPS[step].title}`}
          </p>
          <MetroMap
            all={all}
            you={{ status: statusAt("you", beat), note: "Approve or change it" }}
            revising={step === 3}
            offRoute={["revision_agent"]}
          />
        </div>
        <ol className={styles.steps}>
          {STEPS.map(({ title, text }, index) => (
            <li key={title} className={index === step ? styles.current : undefined}>
              <h3>{title}</h3>
              <p>{text}</p>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
