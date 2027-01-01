import { useEffect, useRef } from "react";

/** Run `look` when the person returns to this tab, as others may have changed things. */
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
    return () => document.removeEventListener("visibilitychange", check);
  }, [active]);
}
