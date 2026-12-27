import "@fontsource-variable/overpass/index.css";
import "./globals.css";

import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { AccountLink } from "@/components/AccountLink";
import { AccountProvider } from "@/lib/account";

import styles from "./layout.module.css";

export const metadata: Metadata = {
  title: "AI Travel Company",
  description:
    "Describe a trip and get a costed day-by-day plan to approve or change.",
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#f3f5f2" },
    { media: "(prefers-color-scheme: dark)", color: "#0f1613" },
  ],
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-IN">
      <body>
        <AccountProvider>
          <header className={styles.header}>
            <Link href="/" className={styles.name}>
              AI Travel Company
            </Link>
            <AccountLink />
          </header>
          <main className={styles.main}>{children}</main>
          <footer className={styles.footer}>
            <Link href="/privacy">Privacy</Link>
          </footer>
        </AccountProvider>
      </body>
    </html>
  );
}
