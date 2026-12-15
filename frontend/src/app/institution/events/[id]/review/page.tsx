import { EventWorkspace } from "@/features/events/management";
import { Protected } from "@/components/protected";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Protected>
      <EventWorkspace id={(await params).id} reviewing />
    </Protected>
  );
}
