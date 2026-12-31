import type { ReactNode } from "react";

import { LinesArt } from "./LinesArt";
import styles from "./Sign.module.css";

/** The green road sign at the top of every page. */
export function Sign({ title, art = true, live = false, children }: {
  title: string;
  /** Leave out the small map where the real one is on the page. */
  art?: boolean;
  /** The title is a message about loading, to be read out. */
  live?: boolean;
  children?: ReactNode;
}) {
  return (
    <div className={art ? `${styles.sign} ${styles.withArt}` : styles.sign}>
      <div className={styles.content}>
        {live ? (
          <p role="status" className={styles.title}>{title}</p>
        ) : (
          <h1 className={styles.title}>{title}</h1>
        )}
        {children}
      </div>
      {art && (
        <div className={styles.art}>
          <LinesArt />
        </div>
      )}
    </div>
  );
}
