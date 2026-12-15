import { Editor } from "@/features/events/editor";
import { Protected } from "@/components/protected";
export default function Page() {
  return (
    <Protected>
      <Editor />
    </Protected>
  );
}
