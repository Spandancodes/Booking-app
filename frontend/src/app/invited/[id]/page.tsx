import { Program } from "@/features/events/program";
import { Protected } from "@/components/protected";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Protected>
      <Program invited id={(await params).id} />
    </Protected>
  );
}
