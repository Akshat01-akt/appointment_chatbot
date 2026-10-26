import { Suspense } from "react";

import { AuthShell } from "@/components/auth-shell";
import { TokenAction } from "@/components/token-action";

export default function AcceptInvitationPage() {
  return (
    <AuthShell title="Join the team" subtitle="You need to be logged in with the email address that was invited.">
      <Suspense>
        <TokenAction endpoint="/invitations/accept" pending="Accepting your invitation…" success="You've joined the team." requiresLogin />
      </Suspense>
    </AuthShell>
  );
}
