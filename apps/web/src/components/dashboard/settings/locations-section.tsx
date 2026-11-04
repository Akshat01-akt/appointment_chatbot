"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";
import { useLocations } from "@/lib/queries";
import { Loading } from "@/components/ui/loading";

const schema = z.object({
  name: z.string().min(1, "Enter a name for this location."),
  address: z.string(),
  timezone: z.string().min(1, "Enter a timezone, for example Asia/Kolkata."),
});
type Values = z.infer<typeof schema>;

export function LocationsSection({ canEdit, defaultTimezone }: { canEdit: boolean; defaultTimezone: string }) {
  const locations = useLocations();
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { name: "", address: "", timezone: defaultTimezone } });

  const refresh = () => queryClient.invalidateQueries({ queryKey: ["locations"] });
  const add = useMutation({
    mutationFn: (values: Values) => api("/locations", { body: { ...values, address: values.address || null } }),
    onSuccess: () => {
      reset({ name: "", address: "", timezone: defaultTimezone });
      refresh();
    },
    onError: (error) => setFormError(applyApiError(error, setError)),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api(`/locations/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
    onError: (error) => setFormError(applyApiError(error, setError)),
  });

  return (
    <div className="grid gap-6">
      {locations.isPending ? (
        <Loading className="text-slate">Loading locations…</Loading>
      ) : locations.isError ? (
        <FormMessage>{locations.error.message}</FormMessage>
      ) : locations.data.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-4 text-slate">
          No locations yet. Add the place where customers visit you.
        </p>
      ) : (
        <ul className="divide-y divide-line panel">
          {locations.data.map((l, i) => (
            <motion.li
              key={l.id}
              initial={{ opacity: 0, y: 12 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.35, delay: i * 0.06, ease: [0.2, 0.7, 0.2, 1] }}
              className="row-hover flex flex-wrap items-center justify-between gap-2 p-4"
            >
              <div>
                <p className="font-semibold">{l.name}</p>
                <p className="text-sm text-slate">{[l.address, l.timezone].filter(Boolean).join(" · ")}</p>
              </div>
              {canEdit ? (
                <Button
                  type="button"
                  variant="danger-outline"
                  size="sm"
                  onClick={() => remove.mutate(l.id)}
                  disabled={remove.isPending}
                  aria-label={`Delete ${l.name}`}
                >
                  Delete
                </Button>
              ) : null}
            </motion.li>
          ))}
        </ul>
      )}

      {canEdit ? (
        <form
          onSubmit={handleSubmit((values) => {
            setFormError(null);
            add.mutate(values);
          })}
          className="form-stagger grid max-w-xl gap-4"
          noValidate
        >
          <h3 className="font-display text-lg font-bold">Add a location</h3>
          {formError ? <FormMessage>{formError}</FormMessage> : null}
          <Field id="loc-name" label="Name" error={errors.name?.message} {...register("name")} />
          <Field id="loc-address" label="Address (optional)" error={errors.address?.message} {...register("address")} />
          <Field id="loc-timezone" label="Timezone" list="timezones" error={errors.timezone?.message} {...register("timezone")} />
          <Button type="submit" disabled={add.isPending} className="justify-self-start">
            {add.isPending ? "Adding…" : "Add location"}
          </Button>
        </form>
      ) : null}
    </div>
  );
}
