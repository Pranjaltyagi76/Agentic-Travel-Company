"use client";

import { Share2, UsersRound } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";

import { useAccount } from "@/lib/account";
import { ApiError, joinTrip, loginUrl, makeInvite, removeMember, saveProblem } from "@/lib/api";
import { shareLink } from "@/lib/share";
import type { Group as GroupData } from "@/lib/types";

import { Button } from "./Button";
import buttons from "./Button.module.css";
import { Confirm } from "./Confirm";
import styles from "./Group.module.css";
import type { People } from "./PlanBody";
import { Part } from "./PlanParts";

const LOOK = { icon: UsersRound, line: "var(--line-flight)" };

/** What the group should call you. Starts as your first name, if we know it. */
function NameForm({ action, busyText, onSend }: {
  action: string;
  busyText: string;
  onSend: (name: string) => Promise<unknown>;
}) {
  const { state } = useAccount();
  const known = state.status === "ready" ? state.me.user?.name.split(/[\s@]/)[0] : "";
  const [typed, setTyped] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const field = useRef<HTMLInputElement>(null);
  const name = typed ?? known ?? "";

  async function send(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    if (!name.trim()) {
      setError("Enter a name.");
      return field.current?.focus();
    }
    setBusy(true);
    setError("");
    try {
      await onSend(name.trim());
    } catch (problem) {
      const status = problem instanceof ApiError ? problem.status : 0;
      setError(
        status === 404 ? "This invite no longer works. Ask for a new link."
          : status === 409 ? "This group is full."
            : saveProblem(problem),
      );
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className={styles.form} onSubmit={send} noValidate>
      <div className={`${styles.field} ${styles.wide}`}>
        <label htmlFor="group-name">Your name, as the group will see it</label>
        <input id="group-name" ref={field} maxLength={40} autoComplete="given-name" value={name}
          onChange={(event) => setTyped(event.target.value)}
          aria-invalid={error ? true : undefined} aria-describedby={error ? "group-name-problem" : undefined} />
      </div>
      {error && <p id="group-name-problem" role="alert" className={styles.error}>{error}</p>}
      <div className={styles.buttons}>
        <Button type="submit" busy={busy && busyText}>{action}</Button>
      </div>
    </form>
  );
}

/** Who is going, and how to invite them. */
export function GroupMembers({ people, title }: { people: People; title: string }) {
  const { group, tripId, onChange } = people;
  const heading = useRef<HTMLParagraphElement>(null);

  if (!group) {
    return (
      <Part title="Going together" look={LOOK} state="settled" empty="">
        <p>
          Invite the people you’re travelling with. They can vote on flights and
          hotels and split costs with you, but only you can change the plan.
        </p>
        <NameForm action="Create invite link" busyText="Creating…"
          onSend={async (name) => onChange(await makeInvite(await tripId(), name))} />
      </Part>
    );
  }

  const owner = group.members.find(({ id }) => id === group.me)?.owner;
  const here = group.members.filter(({ gone }) => !gone);
  return (
    <Part title="Going together" look={LOOK} state="settled" empty="">
      <p ref={heading} tabIndex={-1}>
        {here.length === 1 ? "No one has joined yet." : `${here.length} people are going.`}{" "}
        {owner ? "Only you can change the plan." : "You can vote on flights and hotels and share costs."}
      </p>
      <ul className={styles.rows}>
        {here.map(({ id, name, owner: planner }) => (
          <li key={id}>
            <div>
              {name}
              <span className={styles.quiet}>
                {id === group.me && " (you)"}
                {planner && ", made this plan"}
              </span>
            </div>
            {owner && id !== group.me && (
              <Confirm label="Remove" about={name} yes="Remove" busy="Removing…"
                question={`Remove ${name}? They won’t see the group any more, and the invite link will change.`}
                onYes={async () => {
                  await onChange(await removeMember(await tripId(), id));
                  heading.current?.focus();
                }} />
            )}
            {!owner && id === group.me && (
              <Confirm label="Leave group" yes="Leave" busy="Leaving…"
                question="Leave this group? Costs you’re part of stay, so the others can settle up, and so do photos you added."
                onYes={async () => onChange(await removeMember(await tripId(), id))} />
            )}
          </li>
        ))}
      </ul>
      {owner && <Invite group={group} people={people} title={title} />}
    </Part>
  );
}

function Invite({ group, people, title }: { group: GroupData; people: People; title: string }) {
  const [status, setStatus] = useState("");
  const [link, setLink] = useState("");

  async function share() {
    setStatus("");
    setLink("");
    const url = `${location.origin}/trip/${await people.tripId()}?join=${encodeURIComponent(group.invite ?? "")}`;
    const how = await shareLink(`Join ${title}`, url);
    if (how === "copied") setStatus("Invite link copied.");
    if (how === "blocked") setLink(url);
  }

  return (
    <>
      <p className={styles.quiet}>
        Anyone who opens the invite link can join after signing in with Google, so
        send it only to people who are going.
      </p>
      <div className={styles.buttons}>
        <Button look="secondary" onClick={share}>
          <Share2 size={20} aria-hidden="true" />
          Share invite link
        </Button>
        <Confirm label="Make a new link" yes="Make a new link" busy="Making…"
          question="Make a new link? The old one will stop working. People who joined stay in."
          onYes={async () => {
            await people.onChange(await makeInvite(await people.tripId()));
            setLink("");
            setStatus("New link made. Share it to invite more people.");
          }} />
      </div>
      <p role="status" className={styles.quiet}>{status}</p>
      {link && (
        <div className={styles.field}>
          <label htmlFor="invite-link">Copy this invite link</label>
          <input id="invite-link" readOnly value={link} onFocus={(event) => event.target.select()} />
        </div>
      )}
    </>
  );
}

/** For someone who opened an invite link and isn't in the group yet. */
export function JoinGroup({ tripId, code, onJoin }: {
  tripId: string;
  code: string;
  onJoin: (changed: { group: GroupData | null }) => void;
}) {
  const { state } = useAccount();
  const signedIn = state.status === "ready" && !!state.me.user;
  return (
    <section className={styles.join} aria-labelledby="join">
      <h2 id="join">You’re invited on this trip</h2>
      <p>
        Join to vote on flights and hotels and to split costs. The others will see
        the name you choose, your votes and your shared costs, not your email.
      </p>
      {signedIn ? (
        <NameForm action="Join the trip" busyText="Joining…"
          onSend={async (name) => onJoin(await joinTrip(tripId, code, name))} />
      ) : state.status === "ready" && (
        <div>
          <a className={`${buttons.button} ${buttons.primary}`}
            href={loginUrl(`/trip/${tripId}?join=${encodeURIComponent(code)}`)}>
            Sign in with Google to join
          </a>
        </div>
      )}
      {state.status === "unreachable" && (
        <p className={styles.error}>We couldn’t check your sign-in. Reload the page to try again.</p>
      )}
    </section>
  );
}
