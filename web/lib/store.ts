import { useSyncExternalStore } from "react";

/** A value outside React that components can follow. */
export function createStore<T>(initial: T) {
  let value = initial;
  const followers = new Set<() => void>();
  const follow = (follower: () => void) => {
    followers.add(follower);
    return () => void followers.delete(follower);
  };
  return {
    get: () => value,
    set(next: T) {
      if (next === value) return;
      value = next;
      followers.forEach((follower) => follower());
    },
    follow,
    // The server knows nothing of this browser, so it renders the first value.
    use: () => useSyncExternalStore(follow, () => value, () => initial),
  };
}
