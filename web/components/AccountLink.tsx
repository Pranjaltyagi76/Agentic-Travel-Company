"use client";

import { CircleUserRound, LogIn } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { useMe } from "@/lib/account";
import { loginUrl } from "@/lib/api";

import styles from "./AccountLink.module.css";

/** Sign in, or go to your account: the right side of the header. */
export function AccountLink() {
  const me = useMe();
  const path = usePathname();
  if (!me) return null;
  if (me.user) {
    return (
      <Link href="/account" className={styles.link}>
        <CircleUserRound size={20} aria-hidden="true" />
        <span className={styles.account}>Your account</span>
      </Link>
    );
  }
  if (!me.signin_available) return null;
  // A full page load: the server sends the browser on to Google.
  return (
    <a href={loginUrl(path === "/account" ? "/" : path)} className={styles.link}>
      <LogIn size={20} aria-hidden="true" />
      Sign in
    </a>
  );
}
