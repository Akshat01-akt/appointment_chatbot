"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { SpecialtyFields } from "@/components/dashboard/staff/specialty-fields";
import { TimeOff } from "@/components/dashboard/staff/time-off";
import { WeeklyHours } from "@/components/dashboard/staff/weekly-hours";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useSpecialties } from "@/lib/queries";
import { canWrite } from "@/lib/types";
import type { Role, Service, StaffMember } from "@/lib/types";

const initials = (name: string) =>
  name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0]!.toUpperCase())
    .join("");

export function StaffCard({
  index = 0,
  staff,
  services,
  timeZone,
  canEdit,
  role,
}: {
  index?: number;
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
      setAdded(created.length > 0 ? `Added ${created.length} new ${created.length === 1 ? "service" : "services"} and assigned them to ${staff.name}.` : `No new services were needed for ${staff.name}.`);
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
    <motion.li
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, delay: index * 0.07, ease: [0.2, 0.7, 0.2, 1] }}
      className="row-hover p-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <span aria-hidden className="avatar" data-active={staff.is_active || undefined}>{initials(staff.name)}</span>
          <div>
            <p className="font-semibold">
              {staff.name}
              {staff.is_active ? "" : " (inactive)"}
            </p>
            <p className="text-sm text-slate">{[staff.title, offered.join(", ") || "No services assigned"].filter(Boolean).join(" · ")}</p>
          </div>
        </div>
        <Button type="button" variant={open ? "secondary" : "primary"} size="sm" aria-expanded={open} onClick={() => setOpen(!open)}>
          {open ? "Close" : canEdit ? `Manage ${staff.name}` : `View ${staff.name}`}
        </Button>
      </div>

      <AnimatePresence initial={false}>
      {open ? (
        <motion.div
          key="manage"
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
          transition={{ duration: 0.35, ease: [0.2, 0.7, 0.2, 1] }}
          className="overflow-hidden"
        >
        <div className="form-stagger mt-4 grid gap-6 border-t border-line pt-4">
          {error ? <FormMessage>{error}</FormMessage> : null}
          <section aria-label={`Services for ${staff.name}`}>
            <h3 className="mb-2 font-display text-base font-bold">Services</h3>
            <div className="flex flex-wrap gap-4">
              {services.length === 0 ? <p className="text-sm text-slate">Add a service first.</p> : null}
              {services.map((s) => (
                <label key={s.id} className="chip-check flex items-center gap-2 text-sm">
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
                  <Button
                    type="button"
                    variant="secondary"
                    disabled={addStarters.isPending}
                    onClick={() => { setError(null); setAdded(null); addStarters.mutate(); }}
                  >
                    {addStarters.isPending ? "Adding…" : "Add starter services"}
                  </Button>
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
            <div className="flex flex-wrap gap-3 border-t border-line pt-4">
              <Button type="button" variant="ghost" onClick={() => update.mutate({ is_active: !staff.is_active })}>
                {staff.is_active ? "Deactivate" : "Activate"} {staff.name}
              </Button>
              <Button type="button" variant="danger-outline" onClick={() => { setError(null); remove.mutate(); }}>
                Delete {staff.name}
              </Button>
            </div>
          ) : null}
        </div>
        </motion.div>
      ) : null}
      </AnimatePresence>
    </motion.li>
  );
}
