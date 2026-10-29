"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { TimeOff } from "@/components/dashboard/staff/time-off";
import { WeeklyHours } from "@/components/dashboard/staff/weekly-hours";
import { ApiError, api } from "@/lib/api";
import type { Service, StaffMember } from "@/lib/types";

export function StaffCard({
  staff,
  services,
  timeZone,
  canEdit,
}: {
  staff: StaffMember;
  services: Service[];
  timeZone: string;
  canEdit: boolean;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["staff"] });
    queryClient.invalidateQueries({ queryKey: ["slots"] });
  };
  const onError = (e: unknown) => setError(e instanceof ApiError ? e.message : "Something went wrong.");

  const update = useMutation({
    mutationFn: (body: Record<string, unknown>) => api(`/staff/${staff.id}`, { method: "PATCH", body }),
    onSuccess: refresh,
    onError,
  });
  const remove = useMutation({
    mutationFn: () => api(`/staff/${staff.id}`, { method: "DELETE" }),
    onSuccess: refresh,
    onError,
  });

  // Show the requested assignment immediately; it reverts if the API refuses it.
  const pending = update.isPending ? (update.variables?.service_ids as string[] | undefined) : undefined;
  const assigned = pending ?? staff.service_ids;
  const offered = services.filter((s) => assigned.includes(s.id)).map((s) => s.name);
  const toggleService = (id: string, on: boolean) =>
    update.mutate({ service_ids: on ? [...assigned, id] : assigned.filter((x) => x !== id) });

  return (
    <li className="row-hover p-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold">
            {staff.name}
            {staff.is_active ? "" : " (inactive)"}
          </p>
          <p className="text-sm text-slate">{[staff.title, offered.join(", ") || "No services assigned"].filter(Boolean).join(" · ")}</p>
        </div>
        <button type="button" className="text-sm underline" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Close" : canEdit ? `Manage ${staff.name}` : `View ${staff.name}`}
        </button>
      </div>

      {open ? (
        <div className="mt-4 grid gap-6 border-t border-line pt-4">
          {error ? <FormMessage>{error}</FormMessage> : null}
          <section aria-label={`Services for ${staff.name}`}>
            <h3 className="mb-2 font-display text-base font-bold">Services</h3>
            <div className="flex flex-wrap gap-4">
              {services.length === 0 ? <p className="text-sm text-slate">Add a service first.</p> : null}
              {services.map((s) => (
                <label key={s.id} className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={assigned.includes(s.id)} disabled={!canEdit || update.isPending} onChange={(e) => toggleService(s.id, e.target.checked)} />
                  {s.name}
                </label>
              ))}
            </div>
          </section>
          <section aria-label={`Weekly hours for ${staff.name}`}>
            <h3 className="mb-2 font-display text-base font-bold">Weekly hours</h3>
            <WeeklyHours staffId={staff.id} canEdit={canEdit} />
          </section>
          <section aria-label={`Time off for ${staff.name}`}>
            <h3 className="mb-2 font-display text-base font-bold">Time off</h3>
            <TimeOff staffId={staff.id} timeZone={timeZone} canEdit={canEdit} />
          </section>
          {canEdit ? (
            <div className="flex flex-wrap gap-4 text-sm">
              <button type="button" className="underline" onClick={() => update.mutate({ is_active: !staff.is_active })}>
                {staff.is_active ? "Deactivate" : "Activate"} {staff.name}
              </button>
              <button type="button" className="text-danger underline" onClick={() => { setError(null); remove.mutate(); }}>
                Delete {staff.name}
              </button>
            </div>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}
