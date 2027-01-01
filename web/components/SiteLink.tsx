import { ExternalLink } from "lucide-react";
import type { ReactNode } from "react";

import styles from "./SiteLink.module.css";

/** Opens a search on a booking site. That site never learns our address,
    which for a plan or a shared trip is the key to it. */
export function SiteLink({ href, about, children }: {
  href?: string;
  /** Tells links with the same words apart, for screen readers. */
  about?: string;
  children: ReactNode;
}) {
  if (!href) return null;
  return (
    <a className={styles.link} href={href} target="_blank" rel="noopener noreferrer">
      <span>
        {children}
        <span className="sr-only">{about && `: ${about}`} (opens in a new tab)</span>
      </span>
      <ExternalLink size={16} aria-hidden="true" />
    </a>
  );
}
