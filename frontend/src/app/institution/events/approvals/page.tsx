import { Queue } from "@/features/events/management";
import { Protected } from "@/components/protected";
export default function Page() {
  return (
    <Protected>
      <Queue />
    </Protected>
  );
}
