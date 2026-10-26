"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { ConfigForm } from "@/components/dashboard/receptionist/config-form";
import { PreviewChat } from "@/components/dashboard/receptionist/preview-chat";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useMe, useOrganization, useReceptionist } from "@/lib/queries";

const statusText = {
  draft: "Draft. Customers cannot chat with it yet.",
  published: "Published. Customers can chat with it.",
  paused: "Paused. Customers cannot chat with it until you publish again.",
} as const;

export default function ReceptionistPage() {
  const config = useReceptionist();
  const org = useOrganization();
  const role = useMe().data?.memberships[0]?.role;
  const canEdit = role === "owner" || role === "admin";
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: (action: "publish" | "pause") => api(`/receptionist/${action}`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["receptionist"] }),
  });

  if (config.isPending) return <p className="text-slate" role="status">Loading your receptionist…</p>;
  if (config.isError) return <FormMessage>{config.error.message}</FormMessage>;
  const c = config.data;

  return (
    <>
      <PageHeader title="Receptionist" description="How it talks, what it says when stuck, and a place to try it." />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-lg border border-line bg-surface p-4">
        <div>
          <p className="font-semibold">{statusText[c.status]}</p>
          {org.data ? <p className="text-sm text-slate">Public name: <code>{org.data.slug}</code></p> : null}
        </div>
        {canEdit ? (
          c.status === "published" ? (
            <Button variant="secondary" onClick={() => change.mutate("pause")} disabled={change.isPending}>Pause</Button>
          ) : (
            <Button onClick={() => change.mutate("publish")} disabled={change.isPending}>Publish</Button>
          )
        ) : null}
      </div>
      <div className="grid gap-8 xl:grid-cols-[1fr_1fr]">
        <ConfigForm config={c} canEdit={canEdit} />
        <PreviewChat greeting={c.greeting} name={c.name} />
      </div>
      <p className="mt-6 text-sm text-slate">
        The website chat widget arrives with the next release. Until then, the preview shows exactly how customers will be answered.
      </p>
    </>
  );
}
