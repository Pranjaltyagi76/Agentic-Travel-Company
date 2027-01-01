"use client";

import { RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";

import { useAccount } from "@/lib/account";
import { duration } from "@/lib/activity";
import { ApiError, getOverview, loginUrl, saveProblem, stopPlanning } from "@/lib/api";
import { count, niceDate, resetTime } from "@/lib/format";
import type { Overview, RunStatus } from "@/lib/types";

import styles from "./AdminScreen.module.css";
import { Button } from "./Button";
import buttons from "./Button.module.css";
import { Notice } from "./Notice";
import { Sign } from "./Sign";

const moment = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
const at = (seconds: number) => moment.format(new Date(seconds * 1000));
const number = new Intl.NumberFormat("en-IN");
const megabytes = (bytes: number) => `${number.format(Math.round(bytes / 1024 ** 2))} MB`;
const seconds = (value: number | null) => (value === null ? "–" : value < 10 ? count(value, "second") : duration(value));

const STATUS: Record<RunStatus, string> = {
  running: "Not finished",
  awaiting_review: "Ready to review",
  approved: "Approved",
  failed: "Failed",
};

type Load = { state: "loading" | "missing" | "signed_out" | "unreachable" } | { state: "ready"; now: Overview; seen: Date };

/** For whoever runs the site: is it healthy, and is there quota left? */
export function AdminScreen() {
  const [load, setLoad] = useState<Load>({ state: "loading" });
  const [busy, setBusy] = useState(false);

  const look = useCallback(
    () =>
      getOverview().then(
        (now) => setLoad({ state: "ready", now, seen: new Date() }),
        (error) => {
          const status = error instanceof ApiError ? error.status : 0;
          setLoad({ state: status === 401 ? "signed_out" : status === 404 ? "missing" : "unreachable" });
        },
      ),
    [],
  );
  useEffect(() => {
    void look();
  }, [look]);

  if (load.state === "signed_out") {
    return (
      <Notice
        title="Sign in to see this page"
        action={<a className={`${buttons.button} ${buttons.primary}`} href={loginUrl("/admin")}>Sign in with Google</a>}
      >
        It’s for the people who run the site.
      </Notice>
    );
  }
  if (load.state === "missing") {
    return <Notice title="We can’t find this page" link>It’s only for the people who run the site.</Notice>;
  }
  if (load.state === "unreachable") {
    return (
      <Notice title="We couldn’t load this page" action={<Button onClick={look}>Try again</Button>}>
        If this keeps happening, the backend or its database may be down.
      </Notice>
    );
  }
  if (load.state !== "ready") return <Sign live title="Loading…" />;

  const { now, seen } = load;
  const { queue, plans, storage } = now;
  const today = now.days[0];

  return (
    <>
      <Sign title="How the site is doing">
        <p className={styles.seen}>
          As of {moment.format(seen)}. Counts only: this page never shows people or their trips.
        </p>
      </Sign>
      <div className={styles.refresh}>
        <Button look="secondary" busy={busy && "Refreshing…"} onClick={async () => {
          setBusy(true);
          await look();
          setBusy(false);
        }}>
          <RefreshCw size={18} aria-hidden="true" />
          Refresh
        </Button>
      </div>

      <div className={styles.cards}>
        <Planning stopped={now.stopped} queue={queue} onChange={look} />

        <section className={styles.card} aria-labelledby="today">
          <h2 id="today">Today</h2>
          <p className={styles.big}>{count(today.trips, "new trip")}</p>
          <p>
            {count(today.changes, "change")}, by {count(today.people, "person", "people")}. Starts again
            at {resetTime(now.resets_at)}.
          </p>
          <Gauge label="AI calls set aside" used={today.ai_calls} limit={now.ai_limit} show={number.format} />
        </section>

        <section className={styles.card} aria-labelledby="week">
          <h2 id="week">Plans this week</h2>
          <p className={styles.big}>{plans.failed ? `${plans.failed} of ${plans.asked} failed` : plans.asked ? "None failed" : "No plans yet"}</p>
          <p>
            {count(plans.asked, "plan")} in the last 7 days
            {plans.typical_seconds !== null && `, usually ready in ${duration(plans.typical_seconds)}`}.
          </p>
        </section>

        <section className={styles.card} aria-labelledby="storage">
          <h2 id="storage">Storage</h2>
          <Gauge label="Database" used={storage.database} limit={storage.database_limit} show={megabytes} />
          <Gauge label={count(storage.photos, "photo")} used={storage.photo_bytes} limit={storage.photo_limit} show={megabytes} />
          <p className={styles.quiet}>
            {count(now.people, "account")} and {count(now.trips, "saved trip")}.
          </p>
        </section>
      </div>

      <section className={styles.wide} aria-labelledby="ai">
        <h2 id="ai">AI today</h2>
        {!now.backup && (
          <p className={styles.note}>
            The second AI provider isn’t set up, so planning stops when Groq’s daily quota runs out. The README
            says how to add Cloudflare.
          </p>
        )}
        {now.models.length ? (
          <Table name="AI today" head={["Model", "Calls", "Failed", "Tokens"]} rows={now.models.map(({ model, calls, failed, tokens }) => {
            const [provider, ...name] = model.split("/");
            return [
              <>{provider === "groq" ? "Groq" : "Cloudflare"} <span className={styles.quiet}>{name.at(-1)}</span></>,
              number.format(calls), failed ? <strong className={styles.bad}>{failed}</strong> : 0, number.format(tokens),
            ];
          })} />
        ) : <p>No AI calls yet today.</p>}
      </section>

      <section className={styles.wide} aria-labelledby="problems">
        <h2 id="problems">Problems in the last 7 days</h2>
        {now.problems.length ? (
          <Table name="Problems" words={2} head={["What happened", "Where", "Times", "Last"]} rows={now.problems.map(({ message, level, source, times, last_at }) => [
            <>{level === "error" && <strong className={styles.bad}>Error: </strong>}{message}</>,
            source, number.format(times), at(last_at),
          ])} />
        ) : <p>Nothing went wrong.</p>}
      </section>

      <section className={styles.wide} aria-labelledby="latest">
        <h2 id="latest">Latest plans</h2>
        {plans.latest.length ? (
          <Table name="Latest plans" words={2} head={["Asked", "Now", "Waited", "Took"]} rows={plans.latest.map(({ status, error, asked_at, waited, took }) => [
            at(asked_at),
            <>{status === "failed" ? <strong className={styles.bad}>Failed</strong> : STATUS[status]}{error && <span className={styles.why}>{error}</span>}</>,
            seconds(waited), seconds(took),
          ])} />
        ) : <p>No plans in the last 7 days.</p>}
      </section>

      <section className={styles.wide} aria-labelledby="days">
        <h2 id="days">The last 14 days</h2>
        <Table name="The last 14 days" head={["Day", "People", "New trips", "Changes", "AI calls"]} rows={now.days.map(({ day, people, trips, changes, ai_calls }) => [
          niceDate(day), people, trips, changes, ai_calls,
        ])} />
      </section>
    </>
  );
}

/** The switch that stops all AI work, for when something is wrong. */
function Planning({ stopped, queue, onChange }: {
  stopped: boolean;
  queue: Overview["queue"];
  onChange: () => Promise<unknown>;
}) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const { refresh } = useAccount();

  return (
    <section className={styles.card} aria-labelledby="planning">
      <h2 id="planning">Planning</h2>
      <p role="status" className={`${styles.big} ${stopped ? styles.bad : ""}`}>{stopped ? "Stopped" : "On"}</p>
      <p>
        {queue.working} of {queue.at_once} plans being made, {queue.waiting} waiting.
      </p>
      <p className={styles.quiet}>
        {stopped ? "Nobody can start a trip or ask for changes." : "Stopping it lets plans already asked for finish."}
      </p>
      <Button look="secondary" busy={busy && "Saving…"} onClick={async () => {
        setBusy(true);
        setError("");
        try {
          await stopPlanning(!stopped);
          await Promise.all([onChange(), refresh()]);
        } catch (problem) {
          setError(saveProblem(problem));
        }
        setBusy(false);
      }}>
        {stopped ? "Allow planning again" : "Stop planning for everyone"}
      </Button>
      {error && <p role="alert" className={styles.bad}>{error}</p>}
    </section>
  );
}

function Gauge({ label, used, limit, show }: { label: string; used: number; limit: number; show: (value: number) => string }) {
  const share = Math.min(used / limit, 1);
  return (
    <div className={styles.gauge}>
      <p>
        {label} <span>{show(used)} of {show(limit)}</span>
      </p>
      <div className={styles.track} aria-hidden="true">
        <div data-full={share > 0.85 || undefined} style={{ width: `${share * 100}%` }} />
      </div>
    </div>
  );
}

/** The first `words` columns hold text; the rest line up as numbers. */
function Table({ name, head, rows, words = 1 }: { name: string; head: string[]; rows: React.ReactNode[][]; words?: number }) {
  return (
    <div className={styles.scroll} tabIndex={0} role="group" aria-label={name}>
      <table>
        <thead>
          <tr>{head.map((title, column) => <th key={title} scope="col" data-number={column >= words || undefined}>{title}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((cells, row) => (
            <tr key={row}>{cells.map((cell, column) => <td key={column} data-number={column >= words || undefined}>{cell}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
