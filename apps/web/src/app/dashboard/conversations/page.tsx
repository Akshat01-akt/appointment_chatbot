"use client";

import { Inbox } from "@/components/dashboard/conversations/inbox";
import { PageHeader } from "@/components/dashboard/page-header";
import { useMe, useOrganization } from "@/lib/queries";

export default function ConversationsPage() {
  const org = useOrganization();
  const role = useMe().data?.memberships[0]?.role;
  const canWrite = role === "owner" || role === "admin" || role === "receptionist_manager";

  return (
    <>
      <PageHeader title="Conversations" description="What customers asked, how the receptionist answered, and who needs a person." />
      {role === "staff" ? (
        <p className="rounded-lg border border-dashed border-line p-4 text-slate">Conversations are visible to owners, admins and receptionist managers.</p>
      ) : (
        <Inbox timeZone={org.data?.timezone ?? "UTC"} canWrite={canWrite} />
      )}
    </>
  );
}
