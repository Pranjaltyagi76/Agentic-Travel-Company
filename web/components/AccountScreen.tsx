"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { useAccount } from "@/lib/account";
import { deleteAccount, loginUrl, signOut } from "@/lib/api";
import { limitMessage, resetTime } from "@/lib/format";
import { stopPush } from "@/lib/push";

import styles from "./AccountScreen.module.css";
import { Button } from "./Button";
import buttons from "./Button.module.css";
import { Notice } from "./Notice";
import { Sign } from "./Sign";
import { Bone } from "./Skeleton";

const plural = (count: number, one: string, many: string) => `${count} ${count === 1 ? one : many}`;

export function AccountScreen() {
  const { state, refresh } = useAccount();
  const router = useRouter();
  const [busy, setBusy] = useState<"out" | "delete" | false>(false);
  const [confirming, setConfirming] = useState(false);
  const [error, setError] = useState("");

  // Today's numbers may have changed since the page first loaded.
  useEffect(() => {
    void refresh();
  }, [refresh]);

  if (state.status === "loading") {
    return (
      <>
        <Sign title="Your account">
          <p role="status" className={styles.who}>
            Loading your account…
          </p>
        </Sign>
        {["10rem", "12rem"].map((height) => (
          <div key={height} className={styles.section} style={{ minHeight: height }} aria-hidden="true">
            <Bone width="9rem" height="1.75rem" />
            <Bone width="12rem" />
            <Bone width="12rem" />
          </div>
        ))}
      </>
    );
  }
  if (state.status === "unreachable") {
    return (
      <Notice title="We couldn’t load your account" action={<Button onClick={refresh}>Try again</Button>}>
        Check your connection and try again.
      </Notice>
    );
  }
  const { user, limits, signin_available } = state.me;
  if (!user || !limits) {
    return (
      <Notice
        title="You’re not signed in"
        link
        action={
          signin_available && (
            <a className={`${buttons.button} ${buttons.primary}`} href={loginUrl("/account")}>
              Sign in with Google
            </a>
          )
        }
      >
        Sign in to plan trips and see the ones you saved.
      </Notice>
    );
  }

  async function leave(action: "out" | "delete") {
    if (busy) return;
    setBusy(action);
    setError("");
    try {
      await stopPush().catch(() => {});
      await (action === "out" ? signOut() : deleteAccount());
    } catch {
      setError(
        action === "out"
          ? "We couldn’t sign you out. Check your connection and try again."
          : "We couldn’t delete your account. Check your connection and try again.",
      );
      setBusy(false);
      return;
    }
    await refresh();
    router.push("/");
  }

  return (
    <>
      <Sign title="Your account">
        <p className={styles.who}>
          Signed in with Google as <strong>{user.name}</strong>
          {user.email && user.email !== user.name && <> ({user.email})</>}.
        </p>
      </Sign>

      <section className={styles.section} aria-labelledby="today">
        <h2 id="today">Today</h2>
        {limits.paused ? (
          <p>{limitMessage(limits.stopped ? "stopped" : "everyone", limits.resets_at)}</p>
        ) : (
          <ul className={styles.limits}>
            <li>
              {plural(limits.trips_left, "new trip", "new trips")} left of {limits.trips_per_day}
            </li>
            <li>
              {plural(limits.changes_left, "change", "changes")} left of {limits.changes_per_day}
            </li>
          </ul>
        )}
        {!limits.stopped && (
          <p className={styles.quiet}>These start again at {resetTime(limits.resets_at)} every day.</p>
        )}
      </section>

      {state.me.admin && (
        <section className={styles.section} aria-labelledby="admin">
          <h2 id="admin">You run this site</h2>
          <Link href="/admin">See how it’s doing</Link>
        </section>
      )}

      <section className={styles.section} aria-labelledby="leave">
        <h2 id="leave">Sign out or delete</h2>
        <div className={styles.row}>
          <Button look="secondary" busy={busy === "out" && "Signing out…"} onClick={() => leave("out")}>
            Sign out
          </Button>
          {!confirming && (
            <Button look="secondary" onClick={() => setConfirming(true)}>
              Delete my account
            </Button>
          )}
        </div>
        {confirming && (
          <div className={styles.confirm} role="group" aria-labelledby="confirm-text">
            <p id="confirm-text">
              This deletes your account, your plans and your saved trips. Links you shared will stop
              working. You can’t undo this.
            </p>
            <div className={styles.row}>
              <Button busy={busy === "delete" && "Deleting…"} onClick={() => leave("delete")}>
                Delete everything
              </Button>
              <Button look="secondary" onClick={() => setConfirming(false)}>
                Keep my account
              </Button>
            </div>
          </div>
        )}
        {error && (
          <p role="alert" className={styles.error}>
            {error}
          </p>
        )}
      </section>
    </>
  );
}
