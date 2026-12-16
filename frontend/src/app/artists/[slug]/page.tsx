import { ArtistPage } from "@/features/events/artists";
export default async function Page({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  return <ArtistPage slug={(await params).slug} />;
}
