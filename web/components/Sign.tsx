import type { ReactNode } from "react";

import { LinesArt } from "./LinesArt";
import styles from "./Sign.module.css";

/** The green road sign at the top of every page. */
export function Sign({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className={styles.sign}>
      <div className={styles.content}>
        <h1 className={styles.title}>{title}</h1>
        {children}
      </div>
      <div className={styles.art}>
        <LinesArt />
      </div>
    </div>
  );
}
