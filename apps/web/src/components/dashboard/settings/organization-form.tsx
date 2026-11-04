"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";
import type { Organization } from "@/lib/types";

const schema = z.object({
  name: z.string().min(2, "Enter your business name."),
  timezone: z.string().min(1, "Enter a timezone, for example Asia/Kolkata."),
  industry: z.string(),
});
type Values = z.infer<typeof schema>;

export function OrganizationForm({ organization, canEdit }: { organization: Organization; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: organization.name,
      timezone: organization.timezone,
      industry: organization.industry ?? "",
    },
  });

  const save = useMutation({
    mutationFn: (values: Values) =>
      api<Organization>("/organizations/me", { method: "PATCH", body: { ...values, industry: values.industry || null } }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["organization"], updated);
      queryClient.invalidateQueries({ queryKey: ["me"] });
      reset({ name: updated.name, timezone: updated.timezone, industry: updated.industry ?? "" });
      setSaved(true);
    },
    onError: (error) => setFormError(applyApiError(error, setError)),
  });

  return (
    <form
      onSubmit={handleSubmit((values) => {
        setFormError(null);
        setSaved(false);
        save.mutate(values);
      })}
      className="form-stagger grid max-w-xl gap-4"
      noValidate
    >
      {formError ? <FormMessage>{formError}</FormMessage> : null}
      {saved ? <FormMessage tone="success">Changes saved.</FormMessage> : null}
      <Field id="org-name" label="Business name" disabled={!canEdit} error={errors.name?.message} {...register("name")} />
      <datalist id="timezones">
        {(Intl as unknown as { supportedValuesOf: (k: string) => string[] }).supportedValuesOf("timeZone").map((tz) => (
          <option key={tz} value={tz} />
        ))}
      </datalist>
      <Field id="org-timezone" label="Timezone" list="timezones" disabled={!canEdit} error={errors.timezone?.message} {...register("timezone")} />
      <Field id="org-industry" label="Industry (optional)" disabled={!canEdit} error={errors.industry?.message} {...register("industry")} />
      {canEdit ? (
        <Button type="submit" disabled={save.isPending} className="justify-self-start">
          {save.isPending ? "Saving…" : "Save changes"}
        </Button>
      ) : (
        <p className="text-sm text-slate">Only owners and admins can change these details.</p>
      )}
    </form>
  );
}
