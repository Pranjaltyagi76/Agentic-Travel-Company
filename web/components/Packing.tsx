"use client";

import { Luggage, Plus, X } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";

import { saveProblem } from "@/lib/api";
import { suggestPacking } from "@/lib/packing";
import type { PackingItem, Plan } from "@/lib/types";

import { Button } from "./Button";
import styles from "./Packing.module.css";
import { Part } from "./PlanParts";
import parts from "./PlanParts.module.css";

const MAX_ITEMS = 80; // The API's own limit (backend/trip_edits.py).

/** A private checklist. Every change saves by itself. */
export function Packing({ plan, saved, save }: {
  plan: Plan;
  /** Nothing until the list is first changed. */
  saved?: PackingItem[] | null;
  save: (items: PackingItem[]) => Promise<unknown>;
}) {
  const [items, setItems] = useState(() => saved ?? suggestPacking(plan));
  const [adding, setAdding] = useState("");
  const [error, setError] = useState("");
  const waiting = useRef<PackingItem[]>(undefined);
  const sending = useRef(false);
  const field = useRef<HTMLInputElement>(null);
  const tally = useRef<HTMLParagraphElement>(null);

  // One request at a time, so an older list can't arrive last and win.
  async function change(next: PackingItem[]) {
    setItems(next);
    waiting.current = next;
    if (sending.current) return;
    sending.current = true;
    try {
      while (waiting.current) {
        const list: PackingItem[] = waiting.current;
        waiting.current = undefined;
        await save(list);
      }
      setError("");
    } catch (problem) {
      setError(`Your last change isn’t saved. ${saveProblem(problem)}`);
    } finally {
      sending.current = false;
    }
  }

  function add(event: FormEvent) {
    event.preventDefault();
    const name = adding.trim();
    field.current?.focus();
    if (!name) return;
    setAdding("");
    if (!items.some((item) => item.name.toLowerCase() === name.toLowerCase())) {
      void change([...items, { name, packed: false }]);
    }
  }

  const packed = items.filter((item) => item.packed).length;
  return (
    <Part title="Packing list" look={{ icon: Luggage, line: "var(--line-deals)" }} state="settled" empty="">
      <p className={parts.quiet}>
        {saved ? "" : "We started this from your plan and its weather. "}
        Only you can see it.
      </p>
      <p role="status" ref={tally} tabIndex={-1} className={styles.count}>{packed} of {items.length} packed</p>
      <ul className={styles.items}>
        {items.map((item, index) => (
          <li key={item.name}>
            <label>
              <input type="checkbox" checked={item.packed}
                onChange={() => change(items.map((other, i) => (i === index ? { ...other, packed: !other.packed } : other)))} />
              <span>{item.name}</span>
            </label>
            <button type="button" className={styles.remove} aria-label={`Remove ${item.name}`} onClick={() => {
              void change(items.filter((_, i) => i !== index));
              // The button is gone. Not the text field: phones would open a keyboard.
              tally.current?.focus({ preventScroll: true });
            }}>
              <X size={18} aria-hidden="true" />
            </button>
          </li>
        ))}
      </ul>
      {error && <p role="alert" className={styles.error}>{error}</p>}
      {items.length < MAX_ITEMS && (
        <form className={styles.add} onSubmit={add}>
          <label htmlFor="packing-add">Add something</label>
          <input id="packing-add" ref={field} maxLength={80} autoComplete="off" value={adding}
            onChange={(event) => setAdding(event.target.value)} />
          <Button type="submit" look="secondary">
            <Plus size={20} aria-hidden="true" />
            Add
          </Button>
        </form>
      )}
    </Part>
  );
}
