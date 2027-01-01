import { useEffect, useRef } from "react";

/** Run `look` when the person returns to this tab, or gets back online, as
    things may have changed since. */
export function useComingBack(active: boolean, look: () => unknown) {
  const latest = useRef(look);
  useEffect(() => {
    latest.current = look;
  });
  useEffect(() => {
    if (!active) return;
    const check = () => {
      if (document.visibilityState === "visible") latest.current();
    };
    document.addEventListener("visibilitychange", check);
    window.addEventListener("online", check);
    return () => {
      document.removeEventListener("visibilitychange", check);
      window.removeEventListener("online", check);
    };
  }, [active]);
}
