import { Suspense } from "react";

import { PatientShell } from "@/components/patient/patient-shell";
import { Loading } from "@/components/ui/loading";

export const metadata = { title: "Book an appointment" };

export default function BookLayout({ children }: LayoutProps<"/book/[slug]">) {
  return (
    <Suspense fallback={<Loading className="p-8">Loading…</Loading>}>
      <PatientShell>{children}</PatientShell>
    </Suspense>
  );
}
