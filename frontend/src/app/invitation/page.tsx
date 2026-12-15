import { Accept } from "@/features/events/program";
import { Protected } from "@/components/protected";
export default function Page() {
  return (
    <Protected>
      <Accept />
    </Protected>
  );
}
