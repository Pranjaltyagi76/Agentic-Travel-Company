import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { AgentPreview } from "./AgentPreview";
import { RequestForm } from "./RequestForm";

vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

let scrollTo: (inView: boolean) => void;
let reduced: boolean;

beforeEach(() => {
  reduced = false;
  vi.stubGlobal("matchMedia", () => ({ matches: reduced }));
  vi.stubGlobal("IntersectionObserver", class {
    constructor(callback: (entries: { isIntersecting: boolean }[]) => void) {
      scrollTo = (isIntersecting) => act(() => callback([{ isIntersecting }]));
    }
    observe() {}
    disconnect() {}
  });
});

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

const wait = async (ms: number) => act(async () => void (await vi.advanceTimersByTimeAsync(ms)));
const button = () => screen.getByRole("button").textContent;

test("the preview plays once in view, waits out of view and can be replayed", async () => {
  vi.useFakeTimers();
  render(<AgentPreview />);
  expect(button()).toBe("Play again");
  scrollTo(true);
  expect(button()).toBe("Pause");
  scrollTo(false);
  await wait(60_000);
  expect(button()).toBe("Pause");
  scrollTo(true);
  // Each step sets the timer for the next.
  for (let steps = 0; button() === "Pause" && steps < 30; steps++) await wait(4000);
  expect(button()).toBe("Play again");
  scrollTo(false);
  scrollTo(true);
  expect(button()).toBe("Play again");
});

test("the preview doesn't start by itself for people who want less motion", () => {
  reduced = true;
  render(<AgentPreview />);
  scrollTo(true);
  expect(button()).toBe("Play again");
});

test("an example trip fills in the request, ready to change", async () => {
  render(<RequestForm />);
  const card = screen.getByRole("button", { name: /Mumbai to.*Jaipur/ });
  await userEvent.click(card);
  const field = screen.getByLabelText("Describe your trip") as HTMLTextAreaElement;
  expect(field.value).toMatch(/^A long weekend in Jaipur from Mumbai/);
  expect(document.activeElement).toBe(field);
  expect(card.getAttribute("aria-pressed")).toBe("true");
});
