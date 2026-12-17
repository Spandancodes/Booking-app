import { Protected } from "@/components/protected";
import { OnboardingLink } from "@/components/navigation";
export default function Page() {
  return (
    <Protected>
      <h1>Your dashboard</h1>
      <p>Manage your private profile and institution memberships.</p>
      <OnboardingLink />
    </Protected>
  );
}
