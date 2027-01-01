import { expect, test } from "vitest";

import { balances, settleUp } from "./split";
import type { Expense } from "./types";

const paid = (paid_by: string, amount: number, split_between: string[], kind: Expense["kind"] = "expense"): Expense =>
  ({ id: "x", title: "x", added_by: "a", kind, amount, paid_by, split_between });

test("what one person paid is owed back by the others", () => {
  expect(settleUp([paid("a", 900, ["a", "b", "c"])])).toEqual([
    { from: "b", to: "a", amount: 300 },
    { from: "c", to: "a", amount: 300 },
  ]);
  // Paid for someone else only.
  expect(settleUp([paid("a", 500, ["b"])])).toEqual([{ from: "b", to: "a", amount: 500 }]);
  expect(settleUp([paid("a", 500, ["a"])])).toEqual([]);
  expect(settleUp([])).toEqual([]);
});

test("paying someone back settles it, in part or in full", () => {
  const dinner = paid("a", 900, ["a", "b", "c"]);
  expect(settleUp([dinner, paid("b", 100, ["a"], "payment")])).toContainEqual({ from: "b", to: "a", amount: 200 });
  expect(settleUp([dinner, paid("b", 300, ["a"], "payment"), paid("c", 300, ["a"], "payment")])).toEqual([]);
});

test("debts through a third person become one payment", () => {
  expect(settleUp([paid("a", 100, ["b"]), paid("b", 100, ["c"])])).toEqual([{ from: "c", to: "a", amount: 100 }]);
});

test("rupees are never lost, whatever the amounts", () => {
  const people = ["a", "b", "c", "d", "e", "f", "g"];
  let seed = 7;
  const next = (below: number) => (seed = (seed * 48271) % 2147483647) % below;
  for (let round = 0; round < 300; round += 1) {
    const expenses = Array.from({ length: 1 + next(12) }, () =>
      paid(people[next(7)], 1 + next(100_000), people.filter((_, i) => i === round % 7 || next(2))));
    const left = balances(expenses);
    expect([...left.values()].reduce((sum, amount) => sum + amount, 0)).toBe(0);
    const transfers = settleUp(expenses);
    expect(transfers.length).toBeLessThan(people.length);
    for (const { from, to, amount } of transfers) {
      expect(Number.isInteger(amount) && amount > 0).toBe(true);
      left.set(from, left.get(from)! + amount);
      left.set(to, left.get(to)! - amount);
    }
    expect([...left.values()].every((amount) => amount === 0)).toBe(true);
  }
});
