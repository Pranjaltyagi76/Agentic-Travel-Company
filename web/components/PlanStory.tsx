"use client";

import { Pause, Play, RotateCcw, Route, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { duration } from "@/lib/activity";
import { getEvents } from "@/lib/api";
import { count } from "@/lib/format";
import { headline, isRevision, stations } from "@/lib/progress";
import { lengthOf, momentOf, pacing, toRounds, type Round } from "@/lib/story";

import { AgentBoard, Asked } from "./AgentBoard";
import { Button } from "./Button";
import { LineIcon } from "./LineIcon";
import styles from "./PlanStory.module.css";
import { Bone } from "./Skeleton";

type Load = { state: "loading" } | { state: "failed" } | { state: "ready"; rounds: Round[] };

/** "See how this plan was made": plays back what the agents really did. */
export function PlanStory({ id, approved }: { id: string; approved: boolean }) {
  const [open, setOpen] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);

  return (
    <section className={styles.story} aria-labelledby="story">
      <div className={styles.top}>
        <LineIcon look={{ icon: Route, line: "var(--line-trunk)" }} />
        <div className={styles.words}>
          <h2 id="story">How this plan was made</h2>
          {!open && <p>Watch the agents plan your trip again, step by step.</p>}
        </div>
        <Button
          ref={opener}
          look="secondary"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? <X size={18} aria-hidden="true" /> : <Play size={18} aria-hidden="true" />}
          {open ? "Close" : "See how this plan was made"}
        </Button>
      </div>
      {open && <Story id={id} approved={approved} />}
    </section>
  );
}

function Story({ id, approved }: { id: string; approved: boolean }) {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  const [chosen, setChosen] = useState(0);

  useEffect(() => {
    const left = new AbortController();
    getEvents(id, left.signal).then(
      (events) => !left.signal.aborted && setLoad({ state: "ready", rounds: toRounds(events) }),
      () => !left.signal.aborted && setLoad({ state: "failed" }),
    );
    return () => left.abort();
  }, [id, attempt]);

  if (load.state === "loading") {
    return (
      <div className={styles.loading}>
        <p role="status">Finding what the agents did…</p>
        <Bone height="14rem" />
      </div>
    );
  }
  if (load.state === "failed") {
    return (
      <div className={styles.failed}>
        <p role="alert">We couldn’t load this. Your plan is safe.</p>
        <Button
          look="secondary"
          onClick={() => {
            setLoad({ state: "loading" });
            setAttempt(attempt + 1);
          }}
        >
          Try again
        </Button>
      </div>
    );
  }
  const { rounds } = load;
  if (!rounds.length) return <p>We didn’t keep a record of how this plan was made.</p>;

  return (
    <>
      {rounds.length > 1 && (
        <div className={styles.rounds} role="group" aria-label="Which part to watch">
          {rounds.map((_, index) => (
            <button key={index} type="button" aria-pressed={chosen === index} onClick={() => setChosen(index)}>
              {index ? `Change ${index}` : "First plan"}
            </button>
          ))}
        </div>
      )}
      <Playback
        key={chosen}
        round={rounds[chosen]}
        ending={
          chosen < rounds.length - 1 ? "Asked for a change" : approved ? "Approved" : "Your review"
        }
      />
    </>
  );
}

function Playback({ round, ending }: { round: Round; ending: string }) {
  const end = round.events.length;
  // They asked to watch, so start; people who want less motion get the result.
  const [still] = useState(() => matchMedia("(prefers-reduced-motion: reduce)").matches);
  const [position, setPosition] = useState(still ? end : 0);
  const [playing, setPlaying] = useState(!still);
  const finished = position === end;

  useEffect(() => {
    if (!playing) return;
    const timer = setTimeout(() => {
      setPosition(position + 1);
      if (position + 1 >= end) setPlaying(false);
    }, pacing(round)[position]);
    return () => clearTimeout(timer);
  }, [playing, position, end, round]);

  const { agents, log, plan } = momentOf(round, position);
  const all = stations(agents, plan);
  // Known from the first event, so the map doesn't change shape on the way.
  const revising = round.events[0].agent === "revision_agent";
  const worked = new Set(round.events.map(({ agent }) => agent)).size;
  const took = lengthOf(round);
  const now = finished ? "Finished." : headline(all);

  return (
    <div className={styles.playback} data-paused={!playing && !finished ? "" : undefined}>
      {round.asked && <Asked>{round.asked}</Asked>}
      <div className={styles.controls}>
        <Button
          look="secondary"
          onClick={() => {
            if (finished) setPosition(0);
            setPlaying(!playing);
          }}
        >
          {playing ? <Pause size={18} aria-hidden="true" />
            : finished ? <RotateCcw size={18} aria-hidden="true" />
            : <Play size={18} aria-hidden="true" />}
          {playing ? "Pause" : finished ? "Play again" : "Play"}
        </Button>
        <input
          type="range"
          aria-label="Position"
          aria-valuetext={`Step ${position} of ${end}. ${now}`}
          min={0}
          max={end}
          value={position}
          onChange={(event) => {
            setPlaying(false);
            setPosition(Number(event.target.value));
          }}
        />
        <p className={styles.now}>{now}</p>
      </div>
      <AgentBoard
        all={all}
        you={{
          status: finished && ending !== "Your review" ? "done" : "waiting",
          note: finished ? ending : revising && !isRevisionDone(agents) ? "Asked for a change" : "Your review",
        }}
        revising={revising}
        log={log}
        plan={plan}
      />
      <p className={styles.note}>
        {count(worked, "agent")} worked on this
        {took !== undefined && `, taking ${duration(took)} from start to finish`}. The
        replay is sped up; the times in the activity are the real ones.
      </p>
    </div>
  );
}

const isRevisionDone = (agents: Parameters<typeof isRevision>[0]) =>
  Object.keys(agents).length > 1;
