import { ArtistDesk } from "@/features/events/artists";
import { Protected } from "@/components/protected";
export default async function Page() {
  return (
    <Protected>
      <ArtistDesk admin />
    </Protected>
  );
}
