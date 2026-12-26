import type { ComponentProps } from "react";

import styles from "./Button.module.css";

type Props = ComponentProps<"button"> & {
  look?: "primary" | "secondary" | "stone";
  /** Shows this text and ignores clicks while the action runs. */
  busy?: string | false;
};

export function Button({ look = "primary", busy, children, onClick, ...rest }: Props) {
  // aria-disabled rather than disabled, which would drop keyboard focus.
  return (
    <button
      type="button"
      {...rest}
      className={`${styles.button} ${styles[look]}`}
      aria-disabled={busy ? true : undefined}
      onClick={busy ? (event) => event.preventDefault() : onClick}
    >
      {busy || children}
    </button>
  );
}
