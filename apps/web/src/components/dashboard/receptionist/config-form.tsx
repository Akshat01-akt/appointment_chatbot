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
import type { ReceptionistConfig } from "@/lib/types";

const schema = z.object({
  name: z.string().min(1, "Give your receptionist a name."),
  greeting: z.string().min(1, "Write a greeting.").max(500, "Keep the greeting under 500 characters."),
  tone: z.enum(["friendly", "professional", "casual"]),
  language: z.string().min(2, "Enter a language."),
  fallback_message: z.string().min(1, "Write what to say when it can't help.").max(500),
  handoff_instructions: z.string().max(1000, "Keep this under 1000 characters."),
});
type Values = z.infer<typeof schema>;

const languageOptions = ["English", "Hindi", "Marathi", "Gujarati", "Bengali", "Tamil", "Telugu", "Kannada", "Malayalam", "Punjabi", "Urdu"];
const area = "rounded-md border border-line bg-surface px-3 py-2.5 text-sm";

export function ConfigForm({ config, canEdit }: { config: ReceptionistConfig; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { ...config, handoff_instructions: config.handoff_instructions ?? "" },
  });

  const save = useMutation({
    mutationFn: (v: Values) => api("/receptionist", { method: "PUT", body: v }),
    onSuccess: () => {
      setSaved(true);
      queryClient.invalidateQueries({ queryKey: ["receptionist"] });
    },
    onError: (e) => setFormError(applyApiError(e, setError)),
  });

  return (
    <form
      onSubmit={handleSubmit((v) => { setFormError(null); setSaved(false); save.mutate(v); })}
      className="form-stagger grid gap-4"
      noValidate
    >
      {formError ? <FormMessage>{formError}</FormMessage> : null}
      {saved ? <FormMessage tone="success">Saved. Changes apply to new messages straight away.</FormMessage> : null}
      <Field id="r-name" label="Name" disabled={!canEdit} error={errors.name?.message} {...register("name")} />
      <div className="flex flex-col gap-1.5">
        <label htmlFor="r-greeting" className="text-sm font-medium">Greeting</label>
        <textarea id="r-greeting" rows={2} disabled={!canEdit} className={area} {...register("greeting")} />
        {errors.greeting ? <p className="text-sm text-danger">{errors.greeting.message}</p> : null}
      </div>
      <div className="grid gap-4 sm:grid-cols-2">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="r-tone" className="text-sm font-medium">Tone</label>
          <select id="r-tone" disabled={!canEdit} className={area} {...register("tone")}>
            <option value="friendly">Friendly</option>
            <option value="professional">Professional</option>
            <option value="casual">Casual</option>
          </select>
        </div>
        <div className="flex flex-col gap-1.5">
          <label htmlFor="r-language" className="text-sm font-medium">Language</label>
          <select id="r-language" disabled={!canEdit} className={area} {...register("language")}>
            {(languageOptions.includes(config.language) ? languageOptions : [config.language, ...languageOptions]).map((l) => (
              <option key={l} value={l}>{l}</option>
            ))}
          </select>
          {errors.language ? <p className="text-sm text-danger">{errors.language.message}</p> : null}
        </div>
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="r-fallback" className="text-sm font-medium">When it can&apos;t help</label>
        <textarea id="r-fallback" rows={2} disabled={!canEdit} className={area} {...register("fallback_message")} />
        {errors.fallback_message ? <p className="text-sm text-danger">{errors.fallback_message.message}</p> : null}
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="r-handoff" className="text-sm font-medium">When to hand over to a person (optional)</label>
        <textarea id="r-handoff" rows={3} disabled={!canEdit} className={area} placeholder="For example: always hand over questions about refunds or complaints." {...register("handoff_instructions")} />
        {errors.handoff_instructions ? <p className="text-sm text-danger">{errors.handoff_instructions.message}</p> : null}
      </div>
      {canEdit ? (
        <Button type="submit" disabled={save.isPending} className="justify-self-start">
          {save.isPending ? "Saving…" : "Save changes"}
        </Button>
      ) : (
        <p className="text-sm text-slate">Only owners and admins can change the receptionist.</p>
      )}
    </form>
  );
}
