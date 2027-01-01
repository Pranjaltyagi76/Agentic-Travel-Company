import type { Metadata } from "next";

import { AdminScreen } from "@/components/AdminScreen";

export const metadata: Metadata = {
  title: "How the site is doing | AI Travel Company",
  robots: { index: false },
};

export default function Page() {
  return <AdminScreen />;
}
