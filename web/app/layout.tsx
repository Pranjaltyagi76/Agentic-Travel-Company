import "@fontsource-variable/overpass/index.css";
import "./globals.css";

import type { Metadata, Viewport } from "next";
import Link from "next/link";
import type { ReactNode } from "react";

import { AccountLink } from "@/components/AccountLink";
import { OfflineBar } from "@/components/OfflineBar";
import { AccountProvider } from "@/lib/account";

import styles from "./layout.module.css";

export const metadata: Metadata = {
  title: "AI Travel Company",
  description:
    "Describe a trip and get a costed day-by-day plan to approve or change.",
  appleWebApp: { title: "AI Travel" },
  icons: { apple: "/apple-touch-icon.png" },
};

export const viewport: Viewport = {
  themeColor: [
    { media: "(prefers-color-scheme: light)", color: "#eef2ee" },
    { media: "(prefers-color-scheme: dark)", color: "#0c1310" },
  ],
};

export default function Layout({ children }: { children: ReactNode }) {
  return (
    <html lang="en-IN">
      <body>
        <AccountProvider>
          <header className={styles.header}>
            <Link href="/" className={styles.name}>
              {/* The kilometre stone from icon.svg. */}
              <svg className={styles.mark} viewBox="0 0 32 32" aria-hidden="true">
                <path d="M5 30V14a11 11 0 0 1 22 0v16z" fill="#fff" stroke="#14211b" strokeWidth="2" />
                <path d="M6 14a10 10 0 0 1 20 0v2H6z" fill="#ffc20e" />
                <path d="M11 23h10" stroke="#14211b" strokeWidth="3" />
              </svg>
              AI Travel Company
            </Link>
            <AccountLink />
          </header>
          <OfflineBar />
          <main className={styles.main}>{children}</main>
          <footer className={styles.footer}>
            <Link href="/privacy">Privacy</Link>
            {/* Both services are free as long as we link to them. */}
            <a href="https://www.exchangerate-api.com">Rates By Exchange Rate API</a>
            <a href="https://open-meteo.com/">Weather data by Open-Meteo.com</a>
          </footer>
        </AccountProvider>
      </body>
    </html>
  );
}
