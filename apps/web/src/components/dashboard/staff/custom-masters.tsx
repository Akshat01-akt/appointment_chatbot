"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useFieldArray, useForm } from "react-hook-form";
import { z } from "zod";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";

const list = (text: string, sep: RegExp) => text.split(sep).map((x) => x.trim()).filter(Boolean);

function Dialog({ open, title, onClose, children }: { open: boolean; title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);
  const id = title.replace(/\s+/g, "-").toLowerCase();
  return (
    <dialog ref={ref} className="sheet m-auto w-[min(34rem,calc(100vw-2rem))]" aria-labelledby={id} onClose={onClose}>
      <div className="max-h-[calc(100dvh-3rem)] overflow-y-auto rounded-3xl bg-surface p-6 shadow-2xl">
        <h2 id={id} className="font-display text-xl font-bold">{title}</h2>
        {open ? children : null}
      </div>
    </dialog>
  );
}

const specialtySchema = z.object({
  name: z.string().trim().min(1, "Enter a name."),
  keywords: z.string(),
  symptoms: z.string(),
  wording_notes: z.string(),
  intake_questions: z.string(),
  starters: z.array(
    z.object({
      name: z.string().trim().min(1, "Enter a name."),
      description: z.string(),
      minutes: z.string().refine((v) => /^\d+$/.test(v) && Number(v) > 0, "Enter minutes."),
    }),
  ),
});
type SpecialtyValues = z.infer<typeof specialtySchema>;

function SpecialtyForm({ onDone }: { onDone: () => void }) {
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, control, handleSubmit, setError, formState: { errors } } = useForm<SpecialtyValues>({
    resolver: zodResolver(specialtySchema),
    defaultValues: { name: "", keywords: "", symptoms: "", wording_notes: "", intake_questions: "", starters: [] },
  });
  const starters = useFieldArray({ control, name: "starters" });
  const save = useMutation({
    mutationFn: (v: SpecialtyValues) =>
      api("/masters/specialties", {
        body: {
          name: v.name,
          keywords: list(v.keywords, /,/),
          symptoms: list(v.symptoms, /,/),
          wording_notes: v.wording_notes.trim() || null,
          intake_questions: list(v.intake_questions, /\n/),
          starter_services: v.starters.map((s) => ({
            name: s.name,
            description: s.description.trim() || null,
            duration_minutes: Number(s.minutes),
          })),
        },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["masters", "specialties"] });
      onDone();
    },
    onError: (e) => setFormError(applyApiError(e, setError, { name_taken: "name" })),
  });
  const area = "rounded-md border border-line bg-surface px-3 py-2.5 text-sm";

  return (
    <form onSubmit={handleSubmit((v) => { setFormError(null); save.mutate(v); })} className="mt-4 grid gap-4" noValidate>
      {formError ? <FormMessage>{formError}</FormMessage> : null}
      <Field id="sp-name" label="Name" error={errors.name?.message} {...register("name")} />
      <Field id="sp-keywords" label="Keywords (comma separated)" {...register("keywords")} />
      <Field id="sp-symptoms" label="Symptoms (comma separated)" {...register("symptoms")} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="sp-notes" className="text-sm font-medium">Wording notes (optional)</label>
        <textarea id="sp-notes" rows={2} className={area} {...register("wording_notes")} />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="sp-intake" className="text-sm font-medium">Intake questions (one per line)</label>
        <textarea id="sp-intake" rows={3} className={area} {...register("intake_questions")} />
      </div>
      <div className="grid gap-3">
        {starters.fields.map((f, i) => (
          <div key={f.id} className="grid gap-3 rounded-md border border-line p-3">
            <Field id={`sp-s-${i}-name`} label="Starter service name" error={errors.starters?.[i]?.name?.message} {...register(`starters.${i}.name`)} />
            <Field id={`sp-s-${i}-desc`} label="Description (optional)" {...register(`starters.${i}.description`)} />
            <Field id={`sp-s-${i}-min`} label="Minutes" inputMode="numeric" error={errors.starters?.[i]?.minutes?.message} {...register(`starters.${i}.minutes`)} />
            <Button type="button" variant="danger-outline" size="sm" className="justify-self-start" onClick={() => starters.remove(i)}>Remove starter service</Button>
          </div>
        ))}
        <Button type="button" variant="secondary" className="justify-self-start" onClick={() => starters.append({ name: "", description: "", minutes: "20" })}>
          Add a starter service
        </Button>
      </div>
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save specialty"}</Button>
        <Button type="button" variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

const qualificationSchema = z.object({ name: z.string().trim().min(1, "Enter a name."), field: z.string() });
type QualificationValues = z.infer<typeof qualificationSchema>;

function QualificationForm({ onDone }: { onDone: () => void }) {
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const { register, handleSubmit, setError, formState: { errors } } = useForm<QualificationValues>({
    resolver: zodResolver(qualificationSchema),
    defaultValues: { name: "", field: "" },
  });
  const save = useMutation({
    mutationFn: (v: QualificationValues) => api("/masters/qualifications", { body: { name: v.name, field: v.field.trim() || null } }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["masters", "qualifications"] });
      onDone();
    },
    onError: (e) => setFormError(applyApiError(e, setError, { name_taken: "name" })),
  });
  return (
    <form onSubmit={handleSubmit((v) => { setFormError(null); save.mutate(v); })} className="mt-4 grid gap-4" noValidate>
      {formError ? <FormMessage>{formError}</FormMessage> : null}
      <Field id="ql-name" label="Name" error={errors.name?.message} {...register("name")} />
      <Field id="ql-field" label="Field (optional)" {...register("field")} />
      <div className="flex gap-3">
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save qualification"}</Button>
        <Button type="button" variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}

/** Owner and clinic admin only: the clinic's own specialties and qualifications. */
export function CustomMasters() {
  const [open, setOpen] = useState<"specialty" | "qualification" | null>(null);
  const close = () => setOpen(null);
  return (
    <div className="mt-6 flex flex-wrap gap-3">
      <Button variant="secondary" onClick={() => setOpen("specialty")}>Add your own specialty</Button>
      <Button variant="secondary" onClick={() => setOpen("qualification")}>Add your own qualification</Button>
      <Dialog open={open === "specialty"} title="Add your own specialty" onClose={close}>
        <SpecialtyForm onDone={close} />
      </Dialog>
      <Dialog open={open === "qualification"} title="Add your own qualification" onClose={close}>
        <QualificationForm onDone={close} />
      </Dialog>
    </div>
  );
}
