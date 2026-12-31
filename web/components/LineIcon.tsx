import type { LucideIcon } from "lucide-react";
import type { CSSProperties } from "react";

import styles from "./LineIcon.module.css";

export type Look = {
  icon: LucideIcon;
  /** A metro line colour from globals.css. */
  line: string;
};

/** An icon in its line's colour. Decorative: always put the name beside it. */
export function LineIcon({ look: { icon: Icon, line } }: { look: Look }) {
  return (
    <span className={styles.icon} style={{ "--agent": line } as CSSProperties}>
      <Icon size={20} strokeWidth={2.25} aria-hidden="true" />
    </span>
  );
}
