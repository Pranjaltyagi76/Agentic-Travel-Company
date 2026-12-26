import type { Metadata } from "next";

import { SharedTrip } from "@/components/SharedTrip";

// The address is the only key to a trip, as with plans.
export const metadata: Metadata = {
  title: "A shared trip plan",
  robots: { index: false },
  referrer: "no-referrer",
};

export default async function Page({ params }: PageProps<"/trip/[id]">) {
  const { id } = await params;
  return <SharedTrip key={id} id={id} />;
}
