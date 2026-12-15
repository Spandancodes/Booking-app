import { Edit } from "@/features/events/editor";
import { Protected } from "@/components/protected";
export default async function Page({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  return (
    <Protected>
      <Edit id={(await params).id} />
    </Protected>
  );
}
