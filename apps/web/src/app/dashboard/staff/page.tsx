"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { drop } from "@/components/animations/presets";
import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { CustomMasters } from "@/components/dashboard/staff/custom-masters";
import { SpecialtyFields } from "@/components/dashboard/staff/specialty-fields";
import { StaffCard } from "@/components/dashboard/staff/staff-card";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";
import { useMe, useOrganization, useServices, useStaff } from "@/lib/queries";
import { canWrite } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

const schema = z.object({ name: z.string().min(1, "Enter a name."), title: z.string() });
type Values = z.infer<typeof schema>;

export default function StaffPage() {
  const role = useMe().data?.memberships[0]?.role;
  const canEdit = canWrite(role, "staff");
  const staff = useStaff();
  const services = useServices();
  const organization = useOrganization();
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [specialtyId, setSpecialtyId] = useState<string | null>(null);
  const [qualificationIds, setQualificationIds] = useState<string[]>([]);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { name: "", title: "" } });

  const add = useMutation({
    mutationFn: (v: Values) => api("/staff", {
        body: { name: v.name, title: v.title || null, specialty_id: specialtyId, qualification_ids: qualificationIds },
      }),
    onSuccess: () => {
      reset();
      setSpecialtyId(null);
      setQualificationIds([]);
      setAdding(false);
      queryClient.invalidateQueries({ queryKey: ["staff"] });
    },
    onError: (e) => setFormError(applyApiError(e, setError)),
  });

  const timeZone = organization.data?.timezone ?? "UTC";

  return (
    <>
      <PageHeader title="Staff" description="Who customers can book with, and when they work." />
      {staff.isPending || services.isPending ? (
        <Loading className="text-slate">Loading staff…</Loading>
      ) : staff.isError ? (
        <FormMessage>{staff.error.message}</FormMessage>
      ) : staff.data.length === 0 ? (
        <div className="panel flex items-center gap-4 border-dashed! p-5 text-slate">
          <span aria-hidden className="empty-orb" />
          <p>No staff yet. Add the people customers can book, then set their hours.</p>
        </div>
      ) : (
        <ul className="divide-y divide-line panel">
          {staff.data.map((s, i) => (
            <StaffCard key={s.id} index={i} staff={s} services={services.data ?? []} timeZone={timeZone} canEdit={canEdit} role={role} />
          ))}
        </ul>
      )}

      {canEdit ? (
        <div className="mt-6">
          <AnimatePresence mode="wait" initial={false}>
          {adding ? (
            <motion.div key="form" {...drop}>
            <form
              onSubmit={handleSubmit((v) => { setFormError(null); add.mutate(v); })}
              className="form-stagger grid max-w-xl gap-4 panel p-4"
              noValidate
            >
              <h3 className="font-display text-lg font-bold">Add a staff member</h3>
              {formError ? <FormMessage>{formError}</FormMessage> : null}
              <Field id="staff-name" label="Name" error={errors.name?.message} {...register("name")} />
              <Field id="staff-title" label="Title (optional)" error={errors.title?.message} {...register("title")} />
              <SpecialtyFields
                idPrefix="new-staff"
                specialtyId={specialtyId}
                qualificationIds={qualificationIds}
                onSpecialty={setSpecialtyId}
                onQualifications={setQualificationIds}
              />
              <div className="flex gap-3">
                <Button type="submit" disabled={add.isPending}>{add.isPending ? "Adding…" : "Add staff member"}</Button>
                <Button type="button" variant="secondary" onClick={() => setAdding(false)}>Cancel</Button>
              </div>
            </form>
            </motion.div>
          ) : (
            <motion.div key="add" {...drop}>
              <Button onClick={() => setAdding(true)}>Add a staff member</Button>
            </motion.div>
          )}
          </AnimatePresence>
          {canWrite(role, "masters") ? <CustomMasters /> : null}
        </div>
      ) : (
        <p className="mt-4 text-sm text-slate">Only owners and admins can change staff and schedules.</p>
      )}
    </>
  );
}
