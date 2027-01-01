"use client";

import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from "react";

import { getMe, loginUrl } from "./api";
import { NO_DETAILS, type Details } from "./details";
import type { Me } from "./types";

export type AccountState =
  | { status: "loading" }
  | { status: "ready"; me: Me }
  | { status: "unreachable" };

type Account = { state: AccountState; refresh: () => Promise<void> };

const AccountContext = createContext<Account>({
  state: { status: "loading" },
  refresh: async () => {},
});

/** Who is signed in, for every page. Ask again with `refresh` after changes. */
export function AccountProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AccountState>({ status: "loading" });

  const refresh = useCallback(
    () =>
      getMe().then(
        (me) => setState({ status: "ready", me }),
        // Keep what we knew if only this refresh failed.
        () => setState((known) => (known.status === "ready" ? known : { status: "unreachable" })),
      ),
    [],
  );

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return <AccountContext value={{ state, refresh }}>{children}</AccountContext>;
}

export const useAccount = () => useContext(AccountContext);

/** The signed-in person's details, once known. */
export function useMe(): Me | undefined {
  const { state } = useAccount();
  return state.status === "ready" ? state.me : undefined;
}

export function signIn(next: string) {
  window.location.assign(loginUrl(next));
}

// A trip typed before signing in, kept for this tab until the person is back.
const DRAFT = "ait.draft";

function session(): Storage | null {
  try {
    return window.sessionStorage;
  } catch {
    return null; // Blocked, as in some private windows.
  }
}

export function saveDraft(query: string, details: Details) {
  session()?.setItem(DRAFT, JSON.stringify({ query, details }));
}

/** Hand a kept draft to `restore`, once. */
export function restoreDraft(restore: (query: string, details: Details) => void) {
  const draft = session()?.getItem(DRAFT);
  session()?.removeItem(DRAFT);
  if (!draft) return;
  try {
    const { query, details } = JSON.parse(draft);
    restore(query, { ...NO_DETAILS, ...details });
  } catch {
    restore(draft, NO_DETAILS); // Kept by the site before it had the fields.
  }
}
