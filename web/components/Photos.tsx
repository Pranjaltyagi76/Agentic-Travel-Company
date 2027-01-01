"use client";

import { Camera, ImagePlus } from "lucide-react";
import { useRef, useState, type ChangeEvent } from "react";

import { addPhoto, ApiError, deletePhoto, photoUrl, saveProblem } from "@/lib/api";
import { count } from "@/lib/format";
import { shrink } from "@/lib/shrink";
import type { Photo } from "@/lib/types";

import { Button } from "./Button";
import { Confirm } from "./Confirm";
import styles from "./Photos.module.css";
import type { People } from "./PlanBody";
import { Part } from "./PlanParts";

const MAX_PHOTOS = 12; // The API's own limit (memory/photo_store.py).

/** Photos from the trip, seen only by the people going. */
export function Photos({ people, trip }: {
  people: People;
  /** The saved trip, once there is one. */
  trip?: string;
}) {
  const photos = people.photos ?? [];
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const picker = useRef<HTMLInputElement>(null);
  const tally = useRef<HTMLParagraphElement>(null);
  const owner = !people.group || people.group.members.some(({ id, owner: planner }) => planner && id === people.group?.me);
  const room = MAX_PHOTOS - photos.length;

  async function add(event: ChangeEvent<HTMLInputElement>) {
    const files = [...(event.target.files ?? [])];
    event.target.value = ""; // So the same photo can be picked again.
    if (!files.length || busy) return;
    const problems = new Set<string>();
    if (files.length > room) problems.add(`There’s room for ${MAX_PHOTOS} photos on a trip, so we didn’t add them all.`);
    const chosen = files.slice(0, room);
    setError("");
    try {
      const id = await people.tripId();
      let answer: { photos: Photo[] } | undefined;
      for (const [index, file] of chosen.entries()) {
        setBusy(chosen.length > 1 ? `Adding ${index + 1} of ${chosen.length}…` : "Adding…");
        const small = await shrink(file).catch(() => undefined);
        if (!small) {
          problems.add(`We couldn’t read ${file.name}. Try a JPEG or PNG photo.`);
          continue;
        }
        try {
          answer = await addPhoto(id, small);
        } catch (problem) {
          const status = problem instanceof ApiError ? problem.status : 0;
          problems.add(
            status === 409 ? "This trip has all the photos it can hold."
              : status === 507 ? "Our free photo space is full, so we can’t add more right now."
                : status === 422 ? `We couldn’t read ${file.name}. Try a JPEG or PNG photo.`
                  : saveProblem(problem),
          );
          if (status !== 422) break;
        }
      }
      if (answer) await people.onChange(answer);
    } catch (problem) {
      problems.add(saveProblem(problem));
    } finally {
      setBusy("");
      setError([...problems].join(" "));
    }
  }

  return (
    <Part title="Trip photos" look={{ icon: Camera, line: "var(--line-itinerary)" }} state="settled" empty="">
      <p className={styles.quiet}>
        {people.group ? "Everyone in the group can see these." : "Only you can see these, and anyone you invite to the trip."}{" "}
        They aren’t on the share link. We keep smaller copies, without where they were taken, so keep your originals.
      </p>
      <p ref={tally} tabIndex={-1} role="status" className={styles.tally}>
        {photos.length ? `${photos.length} of ${count(MAX_PHOTOS, "photo")}` : "No photos yet."}
      </p>
      {!!photos.length && trip && (
        <ul className={styles.grid}>
          {photos.map(({ id, by, mine }, index) => {
            const name = `Photo ${index + 1}${mine ? ", added by you" : by && `, added by ${by}`}`;
            return (
              <li key={id}>
                <a href={photoUrl(trip, id)} target="_blank" rel="noopener">
                  {/* Private, and already the right size: nothing for Next to do. */}
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={photoUrl(trip, id)} alt={name} loading="lazy" />
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
                <div className={styles.about}>
                  <span className={styles.quiet}>{mine ? "You" : by}</span>
                  {(mine || owner) && (
                    <Confirm label="Delete" about={name} question="Delete this photo?" yes="Delete" busy="Deleting…"
                      onYes={async () => {
                        await people.onChange(await deletePhoto(trip, id));
                        tally.current?.focus();
                      }} />
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
      {error && <p role="alert" className={styles.error}>{error}</p>}
      {room > 0 && (
        <div>
          <input ref={picker} type="file" accept="image/*" multiple hidden onChange={add} aria-label="Photos to add" />
          <Button look="secondary" busy={busy} onClick={() => picker.current?.click()}>
            <ImagePlus size={20} aria-hidden="true" />
            Add photos
          </Button>
        </div>
      )}
    </Part>
  );
}
