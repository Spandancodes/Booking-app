import { Configure } from "@/features/events/configure";
import { Protected } from "@/components/protected";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Protected>
      <Configure id={(await params).id} />
    </Protected>
  );
}
