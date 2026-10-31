"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { SpecialtyFields } from "@/components/dashboard/staff/specialty-fields";
import { TimeOff } from "@/components/dashboard/staff/time-off";
import { WeeklyHours } from "@/components/dashboard/staff/weekly-hours";
import { ApiError, api } from "@/lib/api";
import { useSpecialties } from "@/lib/queries";
import { canWrite } from "@/lib/types";
import type { Role, Service, StaffMember } from "@/lib/types";

export function StaffCard({
  staff,
  services,
  timeZone,
  canEdit,
  role,
}: {
  staff: StaffMember;
  services: Service[];
  timeZone: string;
  canEdit: boolean;
  role: Role | undefined;
}) {
  const [open, setOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [added, setAdded] = useState<string | null>(null);
  const specialties = useSpecialties();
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

  const starterServices = specialties.data?.find((x) => x.id === staff.specialty_id)?.starter_services ?? [];
  const addStarters = useMutation({
    mutationFn: () => api<Service[]>(`/staff/${staff.id}/starter-services`, { method: "POST" }),
    onSuccess: (created) => {
      setAdded(created.length > 0 ? `Added ${created.length} new ${created.length === 1 ? "service" : "services"} and assigned them to ${staff.name}.` : `Every starter service was already set up for ${staff.name}.`);
      refresh();
      queryClient.invalidateQueries({ queryKey: ["services"] });
    },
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
          <section aria-label={`Specialty for ${staff.name}`}>
            <h3 className="mb-2 font-display text-base font-bold">Specialty and qualifications</h3>
            <SpecialtyFields
              idPrefix={`staff-${staff.id}`}
              specialtyId={staff.specialty_id}
              qualificationIds={staff.qualification_ids}
              disabled={!canEdit || update.isPending}
              onSpecialty={(id) => { setAdded(null); update.mutate({ specialty_id: id }); }}
              onQualifications={(ids) => update.mutate({ qualification_ids: ids })}
            />
            {canWrite(role, "services") && canEdit && starterServices.length > 0 ? (
              <div className="mt-4 max-w-xl rounded-md border border-line p-3">
                <p className="text-sm font-medium">Starter services for this specialty</p>
                <ul aria-label="Starter services to add" className="mt-1 list-disc pl-5 text-sm text-slate">
                  {starterServices.map((x) => (
                    <li key={x.id}>{x.name} · {x.duration_minutes} min</li>
                  ))}
                </ul>
                <div className="mt-3 flex flex-wrap items-center gap-3">
                  <button
                    type="button"
                    className="btn rounded-md border border-line bg-surface/80 px-3 py-2 text-sm font-semibold hover:bg-surface disabled:opacity-60"
                    disabled={addStarters.isPending}
                    onClick={() => { setError(null); setAdded(null); addStarters.mutate(); }}
                  >
                    {addStarters.isPending ? "Adding…" : "Add starter services"}
                  </button>
                  {added ? <p role="status" className="text-sm">{added}</p> : null}
                </div>
              </div>
            ) : null}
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
