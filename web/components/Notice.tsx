import Link from "next/link";
import type { ReactNode } from "react";

import styles from "./Notice.module.css";

/** A whole-page message for when there is no plan to show. */
export function Notice({
  title,
  link = false,
  action,
  children,
}: {
  title: string;
  link?: boolean;
  action?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className={styles.notice}>
      <h1>{title}</h1>
      <p>{children}</p>
      {action}
      {link && <Link href="/">Plan a trip</Link>}
    </div>
  );
}
