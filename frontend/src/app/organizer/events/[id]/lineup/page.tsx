import { Lineup } from "@/features/events/lineup";
import { Protected } from "@/components/protected";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Protected>
      <Lineup id={(await params).id} />
    </Protected>
  );
}
