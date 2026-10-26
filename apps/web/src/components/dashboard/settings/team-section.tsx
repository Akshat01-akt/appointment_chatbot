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
import { useMembers } from "@/lib/queries";
import { type Role, roleLabels } from "@/lib/types";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  role: z.enum(["owner", "admin", "receptionist_manager", "staff"]),
});
type Values = z.infer<typeof schema>;

export function TeamSection({ canView, canInvite }: { canView: boolean; canInvite: boolean }) {
  const members = useMembers(canView);
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { role: "staff" } });

  const invite = useMutation({
    mutationFn: (values: Values) => api("/organizations/me/invitations", { body: values }),
    onSuccess: (_, values) => {
      setSentTo(values.email);
      reset({ email: "", role: values.role });
      queryClient.invalidateQueries({ queryKey: ["members"] });
    },
    onError: (error) => setFormError(applyApiError(error, setError, { already_member: "email" })),
  });

  if (!canView) return <p className="text-sm text-slate">Your role can&apos;t see the team list.</p>;

  return (
    <div className="grid gap-6">
      {members.isPending ? (
        <p className="text-slate" role="status">Loading team…</p>
      ) : members.isError ? (
        <FormMessage>{members.error.message}</FormMessage>
      ) : (
        <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
          {members.data.map((m) => (
            <li key={m.user_id} className="flex flex-wrap items-center justify-between gap-2 p-4">
              <div>
                <p className="font-semibold">{m.full_name}</p>
                <p className="text-sm text-slate">{m.email}</p>
              </div>
              <span className="text-sm">{roleLabels[m.role]}</span>
            </li>
          ))}
        </ul>
      )}

      {canInvite ? (
        <form
          onSubmit={handleSubmit((values) => {
            setFormError(null);
            setSentTo(null);
            invite.mutate(values);
          })}
          className="grid max-w-xl gap-4"
          noValidate
        >
          <h3 className="font-display text-lg font-bold">Invite someone</h3>
          {formError ? <FormMessage>{formError}</FormMessage> : null}
          {sentTo ? <FormMessage tone="success">Invitation sent to {sentTo}.</FormMessage> : null}
          <Field id="invite-email" label="Email" type="email" error={errors.email?.message} {...register("email")} />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="invite-role" className="text-sm font-medium">Role</label>
            <select id="invite-role" className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm" {...register("role")}>
              {(Object.keys(roleLabels) as Role[]).map((r) => (
                <option key={r} value={r}>{roleLabels[r]}</option>
              ))}
            </select>
          </div>
          <Button type="submit" disabled={invite.isPending} className="justify-self-start">
            {invite.isPending ? "Sending…" : "Send invitation"}
          </Button>
        </form>
      ) : null}
    </div>
  );
}
