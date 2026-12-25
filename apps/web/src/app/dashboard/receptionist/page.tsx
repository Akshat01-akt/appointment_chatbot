"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";

import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { BookingLink } from "@/components/dashboard/receptionist/booking-link";
import { ConfigForm } from "@/components/dashboard/receptionist/config-form";
import { PreviewChat } from "@/components/dashboard/receptionist/preview-chat";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { canWrite } from "@/lib/types";
import { useMe, useOrganization, useReceptionist } from "@/lib/queries";
import { Loading } from "@/components/ui/loading";

const statusText = {
  draft: "Draft. Customers cannot chat with it yet.",
  published: "Published. Customers can chat with it.",
  paused: "Paused. Customers cannot chat with it until you publish again.",
} as const;

export default function ReceptionistPage() {
  const config = useReceptionist();
  const org = useOrganization();
  const role = useMe().data?.memberships[0]?.role;
  const canEdit = canWrite(role, "receptionist");
  const queryClient = useQueryClient();
  const change = useMutation({
    mutationFn: (action: "publish" | "pause") => api(`/receptionist/${action}`, { method: "POST" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["receptionist"] }),
  });

  if (config.isPending) return <Loading className="text-slate">Loading your receptionist…</Loading>;
  if (config.isError) return <FormMessage>{config.error.message}</FormMessage>;
  const c = config.data;

  return (
    <>
      <PageHeader title="Receptionist" description="How it talks, what it says when stuck, and a place to try it." />
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 panel p-4">
        <div>
          <p className="flex items-center gap-2 font-semibold">
            <span aria-hidden className="live-dot" data-state={c.status} />
            {statusText[c.status]}
          </p>
          {org.data ? <p className="text-sm text-slate">Booking page: <code>/book/{org.data.slug}</code></p> : null}
        </div>
        {canEdit ? (
          c.status === "published" ? (
            <Button variant="secondary" onClick={() => change.mutate("pause")} disabled={change.isPending}>Pause</Button>
          ) : (
            <Button onClick={() => change.mutate("publish")} disabled={change.isPending}>Publish</Button>
          )
        ) : null}
      </div>
      {org.data ? <BookingLink slug={org.data.slug} live={c.status === "published"} /> : null}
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
