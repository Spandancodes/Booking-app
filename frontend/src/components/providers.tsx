"use client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useEffect, useState } from "react";
export function Providers({ children }: { children: React.ReactNode }) {
  const [client] = useState(
    () =>
      new QueryClient({
        defaultOptions: { queries: { retry: false, staleTime: 15000 } },
      }),
  );
  useEffect(() => {
    function reset() {
      client.clear();
      window.location.reload();
    }
    function restore(e: PageTransitionEvent) {
      if (e.persisted) reset();
    }
    const channel =
      typeof BroadcastChannel === "function"
        ? new BroadcastChannel("campus-account-change")
        : null;
    channel?.addEventListener("message", reset);
    window.addEventListener("pageshow", restore);
    return () => {
      channel?.close();
      window.removeEventListener("pageshow", restore);
    };
  }, [client]);
  return <QueryClientProvider client={client}>{children}</QueryClientProvider>;
}
