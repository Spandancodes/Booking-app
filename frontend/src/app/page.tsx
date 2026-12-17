import { Suspense } from "react";
import { Market } from "@/features/discovery/market";
export default function Home() {
  return (
    <Suspense fallback={<h1>Explore campus events</h1>}>
      <Market />
    </Suspense>
  );
}
