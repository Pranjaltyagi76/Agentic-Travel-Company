import type { Group } from "./types";

export type Transfer = { from: string; to: string; amount: number };

/** What each member is owed; below zero, what they owe. Always adds up to 0. */
export function balances(expenses: Group["expenses"]) {
  const owed = new Map<string, number>();
  const add = (member: string, amount: number) => owed.set(member, (owed.get(member) ?? 0) + amount);
  for (const { amount, paid_by, split_between: people } of expenses) {
    add(paid_by, amount);
    // In whole rupees: the first few pay the one that is left over.
    people.forEach((member, i) => add(member, -Math.floor(amount / people.length) - (i < amount % people.length ? 1 : 0)));
  }
  return owed;
}

/** Who should pay whom so that everyone is even, in few payments. */
export function settleUp(expenses: Group["expenses"]): Transfer[] {
  const left = [...balances(expenses)].map(([member, amount]) => ({ member, amount }));
  const transfers: Transfer[] = [];
  for (;;) {
    left.sort((a, b) => a.amount - b.amount);
    const debtor = left[0];
    const creditor = left[left.length - 1];
    if (!debtor || debtor.amount >= 0) return transfers;
    const amount = Math.min(-debtor.amount, creditor.amount);
    transfers.push({ from: debtor.member, to: creditor.member, amount });
    debtor.amount += amount;
    creditor.amount -= amount;
  }
}
