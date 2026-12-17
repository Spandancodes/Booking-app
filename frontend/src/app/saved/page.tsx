import { Suspense } from "react";
import { Market } from "@/features/discovery/market";
export default function Saved() {
  return (
    <Suspense>
      <Market saved />
    </Suspense>
  );
}
