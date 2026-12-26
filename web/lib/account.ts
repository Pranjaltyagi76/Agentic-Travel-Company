/**
 * Until there are accounts, this browser has a random id that keeps a list
 * of saved trips. Anyone with the id can see and delete that list, so it
 * never leaves this browser except to the API.
 */
const ACCOUNT = "ait.account";
const SAVED = "ait.saved";

let fallback = "";

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null; // Blocked, as in some private windows.
  }
}

const newId = () => crypto.randomUUID().replaceAll("-", "");

/** This browser's id, made on first use. */
export function accountId(): string {
  const store = storage();
  const saved = store?.getItem(ACCOUNT);
  if (saved && /^[0-9a-f]{32}$/.test(saved)) return saved;
  const id = newId();
  if (store) store.setItem(ACCOUNT, id);
  else fallback ||= id;
  return store ? id : fallback;
}

/** Whether this browser has saved anything yet. */
export const hasAccount = () => !!storage()?.getItem(ACCOUNT);

function savedRuns(): Record<string, string> {
  try {
    return JSON.parse(storage()?.getItem(SAVED) ?? "{}");
  } catch {
    return {};
  }
}

/** The saved trip made from a plan, if this browser saved it. */
export const savedTripFor = (runId: string): string | undefined => savedRuns()[runId];

export function rememberSaved(runId: string, tripId: string) {
  storage()?.setItem(SAVED, JSON.stringify({ ...savedRuns(), [runId]: tripId }));
}

export function forgetSaved(tripId: string) {
  const runs = Object.entries(savedRuns()).filter(([, trip]) => trip !== tripId);
  storage()?.setItem(SAVED, JSON.stringify(Object.fromEntries(runs)));
}
