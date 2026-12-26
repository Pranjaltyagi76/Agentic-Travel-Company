import type { Metadata } from "next";

import { AccountScreen } from "@/components/AccountScreen";

export const metadata: Metadata = {
  title: "Your account | AI Travel Company",
  robots: { index: false },
};

export default function Page() {
  return <AccountScreen />;
}
