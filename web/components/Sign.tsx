import type { ReactNode } from "react";

import styles from "./Sign.module.css";

/** The green road sign at the top of every page. */
export function Sign({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className={styles.sign}>
      <h1 className={styles.title}>{title}</h1>
      {children}
    </div>
  );
}
