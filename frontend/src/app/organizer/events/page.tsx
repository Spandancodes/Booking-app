import { Organizer } from "@/features/events/management";
import { Protected } from "@/components/protected";
export default function Page() {
  return (
    <Protected>
      <Organizer list />
    </Protected>
  );
}
