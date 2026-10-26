import { SessionGate } from "@/components/dashboard/session-gate";

export default function DashboardLayout({ children }: LayoutProps<"/dashboard">) {
  return <SessionGate>{children}</SessionGate>;
}
