import { Suspense } from "react";

import { AuthShell } from "@/components/auth-shell";
import { TokenAction } from "@/components/token-action";

export default function VerifyEmailPage() {
  return (
    <AuthShell title="Verify your email" subtitle="One moment while we confirm your address.">
      <Suspense>
        <TokenAction endpoint="/auth/verify-email" pending="Verifying…" success="Your email is verified." />
      </Suspense>
    </AuthShell>
  );
}
