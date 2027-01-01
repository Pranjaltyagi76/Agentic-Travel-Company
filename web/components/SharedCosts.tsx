"use client";

import { Plus, ReceiptIndianRupee } from "lucide-react";
import { useRef, useState, type FormEvent } from "react";

import { addExpense, deleteExpense, saveProblem } from "@/lib/api";
import { money } from "@/lib/format";
import { settleUp, type Transfer } from "@/lib/split";
import type { Group, NewExpense } from "@/lib/types";

import { Button } from "./Button";
import { Confirm } from "./Confirm";
import styles from "./Group.module.css";
import type { People } from "./PlanBody";
import { Part } from "./PlanParts";

/** What people in the group paid for each other, and how to get even. */
export function SharedCosts({ people, group }: { people: People; group: Group }) {
  const [adding, setAdding] = useState(false);
  const [settling, setSettling] = useState("");
  const [error, setError] = useState("");
  const summary = useRef<HTMLParagraphElement>(null);
  const owner = group.members.find(({ id }) => id === group.me)?.owner;
  const transfers = settleUp(group.expenses);
  const spent = group.expenses.reduce((sum, { kind, amount }) => sum + (kind === "expense" ? amount : 0), 0);

  const nameOf = (id: string, start = false) =>
    id === group.me ? (start ? "You" : "you") : (group.members.find((member) => member.id === id)?.name ?? "Someone");
  const send = async (expense: NewExpense) => people.onChange(await addExpense(await people.tripId(), expense));
  // What had focus is about to go away.
  const focusSummary = () => summary.current?.focus();

  async function settle({ from, to, amount }: Transfer) {
    if (settling) return;
    setSettling(from + to);
    setError("");
    try {
      await send({ kind: "payment", amount, paid_by: from, split_between: [to] });
      focusSummary();
    } catch (problem) {
      setError(saveProblem(problem));
    } finally {
      setSettling("");
    }
  }

  return (
    <Part title="Shared costs" look={{ icon: ReceiptIndianRupee, line: "var(--line-budget)" }} state="settled" empty="">
      <p className={styles.quiet}>
        Note what anyone paid for the group and we’ll work out who owes whom. We
        don’t move any money. Everyone in the group sees this.
      </p>
      <p ref={summary} tabIndex={-1}>
        {!group.expenses.length ? "No shared costs yet."
          : `${money(spent)} spent together. ${transfers.length ? "To get even:" : "Everyone is even."}`}
      </p>
      {!!transfers.length && (
        <ul className={styles.owing}>
          {transfers.map((transfer) => {
            const { from, to, amount } = transfer;
            return (
              <li key={from + to}>
                <p>{nameOf(from, true)} {from === group.me ? "pay" : "pays"} {nameOf(to)} {money(amount)}</p>
                {(owner || from === group.me || to === group.me) && (
                  <Button look="secondary" busy={settling === from + to && "Saving…"} onClick={() => settle(transfer)}>
                    Mark as paid
                    <span className="sr-only">: {nameOf(from)} to {nameOf(to)}</span>
                  </Button>
                )}
              </li>
            );
          })}
        </ul>
      )}
      {error && <p role="alert" className={styles.error}>{error}</p>}

      {adding ? (
        <ExpenseForm group={group} onSend={send} onClose={() => {
          setAdding(false);
          focusSummary();
        }} />
      ) : (
        <div>
          <Button onClick={() => setAdding(true)}>
            <Plus size={20} aria-hidden="true" />
            Add a cost
          </Button>
        </div>
      )}

      {!!group.expenses.length && (
        <ul className={styles.rows} aria-label="Costs, newest first">
          {[...group.expenses].reverse().map(({ id, kind, title, amount, paid_by, split_between, added_by }) => (
            <li key={id}>
              <div>
                {kind === "payment"
                  ? <strong>{nameOf(paid_by, true)} paid {nameOf(split_between[0])} back</strong>
                  : <strong>{title}</strong>}
                {kind === "expense" && (
                  <p className={styles.quiet}>
                    {nameOf(paid_by, true)} paid, for {split_between.map((member) => nameOf(member)).join(", ")}
                  </p>
                )}
              </div>
              <span>{money(amount)}</span>
              {(owner || added_by === group.me) && (
                <Confirm label="Delete" about={title || `${nameOf(paid_by)} paid ${nameOf(split_between[0])}`}
                  question="Delete this? What everyone owes will change." yes="Delete" busy="Deleting…"
                  onYes={async () => {
                    await people.onChange(await deleteExpense(await people.tripId(), id));
                    focusSummary();
                  }} />
              )}
            </li>
          ))}
        </ul>
      )}
    </Part>
  );
}

function ExpenseForm({ group, onSend, onClose }: {
  group: Group;
  onSend: (expense: NewExpense) => Promise<unknown>;
  onClose: () => void;
}) {
  const here = group.members.filter(({ gone }) => !gone);
  const [title, setTitle] = useState("");
  const [paid, setPaid] = useState("");
  const [payer, setPayer] = useState(group.me);
  const [left, setLeft] = useState<string[]>([]);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<{ at: "title" | "amount" | "people" | "form"; message: string }>();
  const titleField = useRef<HTMLInputElement>(null);
  const amountField = useRef<HTMLInputElement>(null);
  const firstPerson = useRef<HTMLInputElement>(null);

  async function save(event: FormEvent) {
    event.preventDefault();
    if (busy) return;
    const amount = Math.round(Number(paid.replace(/[₹,\s]/g, "")));
    const split_between = here.map(({ id }) => id).filter((id) => !left.includes(id));
    if (!title.trim()) {
      setProblem({ at: "title", message: "Say what it was for." });
      return titleField.current?.focus();
    }
    if (!(amount >= 1 && amount <= 100_000_000)) {
      setProblem({ at: "amount", message: "Enter the amount in rupees, like 1,200." });
      return amountField.current?.focus();
    }
    if (!split_between.length) {
      setProblem({ at: "people", message: "Choose at least one person to split it between." });
      return firstPerson.current?.focus();
    }
    setBusy(true);
    setProblem(undefined);
    try {
      await onSend({ kind: "expense", title: title.trim(), amount, paid_by: payer, split_between });
      onClose();
    } catch (error) {
      setProblem({ at: "form", message: saveProblem(error) });
      setBusy(false);
    }
  }

  const wrong = (at: "title" | "amount" | "people") =>
    problem?.at === at && { "aria-invalid": true, "aria-describedby": "cost-problem" };

  return (
    <form className={styles.form} onSubmit={save} noValidate aria-label="Add a cost">
      <div className={styles.field}>
        <label htmlFor="cost-title">What was it for?</label>
        <input id="cost-title" ref={titleField} autoFocus maxLength={80} autoComplete="off" value={title}
          onChange={(event) => setTitle(event.target.value)} {...wrong("title")} />
      </div>
      <div className={styles.field}>
        <label htmlFor="cost-amount">Amount, in ₹</label>
        <input id="cost-amount" ref={amountField} inputMode="numeric" autoComplete="off" value={paid}
          onChange={(event) => setPaid(event.target.value)} {...wrong("amount")} />
      </div>
      <div className={styles.field}>
        <label htmlFor="cost-payer">Who paid?</label>
        <select id="cost-payer" value={payer} onChange={(event) => setPayer(event.target.value)}>
          {here.map(({ id, name }) => <option key={id} value={id}>{id === group.me ? `${name} (you)` : name}</option>)}
        </select>
      </div>
      <fieldset className={styles.people}>
        <legend>Split equally between</legend>
        {here.map(({ id, name }, index) => (
          <label key={id}>
            <input type="checkbox" ref={index ? undefined : firstPerson} checked={!left.includes(id)}
              onChange={() => setLeft(left.includes(id) ? left.filter((other) => other !== id) : [...left, id])}
              {...(!index && wrong("people"))} />
            {name}
          </label>
        ))}
      </fieldset>
      {problem && <p id="cost-problem" role="alert" className={styles.error}>{problem.message}</p>}
      <div className={styles.buttons}>
        <Button type="submit" busy={busy && "Saving…"}>Save cost</Button>
        {!busy && <Button look="secondary" onClick={onClose}>Cancel</Button>}
      </div>
    </form>
  );
}
