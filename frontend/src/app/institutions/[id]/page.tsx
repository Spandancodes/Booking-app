import { Suspense } from "react";
import { Market } from "@/features/discovery/market";
export default async function Institution({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Suspense>
      <Market institution={(await params).id} />
    </Suspense>
  );
}
