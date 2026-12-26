import type { Metadata } from "next";

import { PlanScreen } from "@/components/PlanScreen";

// The address is the only key to a plan, so keep it out of search engines
// and out of the Referer header sent to other sites.
export const metadata: Metadata = {
  title: "Your trip plan",
  robots: { index: false },
  referrer: "no-referrer",
};

export default async function Page({ params }: PageProps<"/plan/[id]">) {
  const { id } = await params;
  return <PlanScreen key={id} id={id} />;
}
