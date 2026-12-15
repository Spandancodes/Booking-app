import { PublicDetail } from "@/features/events/discovery";
export default async function Page({
  params,
}: {
  params: Promise<{ slug: string }>;
}) {
  return <PublicDetail slug={(await params).slug} />;
}
