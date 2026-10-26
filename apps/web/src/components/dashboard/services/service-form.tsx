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
import type { Service } from "@/lib/types";

const whole = (label: string, min = 0) =>
  z.coerce.number<number>({ error: `${label} must be a number.` }).int(`${label} must be a whole number.`).min(min, `${label} can't be below ${min}.`);

const schema = z.object({
  name: z.string().min(1, "Enter a service name."),
  duration_minutes: whole("Duration", 5),
  price: z.coerce.number<number>({ error: "Price must be a number." }).min(0, "Price can't be negative."),
  buffer_before_minutes: whole("Buffer before"),
  buffer_after_minutes: whole("Buffer after"),
  lead_time_minutes: whole("Minimum notice"),
  cancellation_window_hours: whole("Cancellation window"),
});
type Input = z.input<typeof schema>;
type Values = z.output<typeof schema>;

export function ServiceForm({ service, onDone }: { service?: Service; onDone: () => void }) {
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Input, unknown, Values>({
    resolver: zodResolver(schema),
    defaultValues: {
      name: service?.name ?? "",
      duration_minutes: service?.duration_minutes ?? 30,
      price: service ? service.price_minor / 100 : 0,
      buffer_before_minutes: service?.buffer_before_minutes ?? 0,
      buffer_after_minutes: service?.buffer_after_minutes ?? 0,
      lead_time_minutes: service?.lead_time_minutes ?? 60,
      cancellation_window_hours: service?.cancellation_window_hours ?? 24,
    },
  });

  const save = useMutation({
    mutationFn: ({ price, ...rest }: Values) => {
      const body = { ...rest, price_minor: Math.round(price * 100) };
      return service
        ? api(`/services/${service.id}`, { method: "PATCH", body })
        : api("/services", { body });
    },
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["services"] });
      onDone();
    },
    onError: (error) => setFormError(applyApiError(error, setError)),
  });

  return (
    <form
      onSubmit={handleSubmit((values) => {
        setFormError(null);
        save.mutate(values);
      })}
      className="grid gap-4 rounded-lg border border-line bg-surface p-4 sm:grid-cols-2"
      noValidate
    >
      <h3 className="font-display text-lg font-bold sm:col-span-2">{service ? `Edit ${service.name}` : "Add a service"}</h3>
      {formError ? <div className="sm:col-span-2"><FormMessage>{formError}</FormMessage></div> : null}
      <div className="sm:col-span-2">
        <Field id="svc-name" label="Name" error={errors.name?.message} {...register("name")} />
      </div>
      <Field id="svc-duration" label="Duration (minutes)" type="number" error={errors.duration_minutes?.message} {...register("duration_minutes")} />
      <Field id="svc-price" label="Price" type="number" step="0.01" error={errors.price?.message} {...register("price")} />
      <Field id="svc-before" label="Buffer before (minutes)" type="number" error={errors.buffer_before_minutes?.message} {...register("buffer_before_minutes")} />
      <Field id="svc-after" label="Buffer after (minutes)" type="number" error={errors.buffer_after_minutes?.message} {...register("buffer_after_minutes")} />
      <Field id="svc-lead" label="Minimum notice (minutes)" type="number" error={errors.lead_time_minutes?.message} {...register("lead_time_minutes")} />
      <Field id="svc-cancel" label="Customer can change up to (hours before)" type="number" error={errors.cancellation_window_hours?.message} {...register("cancellation_window_hours")} />
      <div className="flex gap-3 sm:col-span-2">
        <Button type="submit" disabled={save.isPending}>
          {save.isPending ? "Saving…" : service ? "Save changes" : "Add service"}
        </Button>
        <Button type="button" variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
    </form>
  );
}
