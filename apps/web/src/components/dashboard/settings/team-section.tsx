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
import { useMe, useMembers } from "@/lib/queries";
import { canAssign, type Role, roleLabels } from "@/lib/types";
import { MemberAccess } from "./member-access";
import { Loading } from "@/components/ui/loading";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  role: z.enum(["owner", "clinic_admin", "branch_admin", "doctor", "receptionist"]),
});
type Values = z.infer<typeof schema>;

export function TeamSection({ canView, canInvite }: { canView: boolean; canInvite: boolean }) {
  const members = useMembers(canView);
  const me = useMe().data;
  const actorRole = me?.memberships[0]?.role;
  const [open, setOpen] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [sentTo, setSentTo] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    formState: { errors },
  } = useForm<Values>({ resolver: zodResolver(schema), defaultValues: { role: "receptionist" } });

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
        <Loading className="text-slate">Loading team…</Loading>
      ) : members.isError ? (
        <FormMessage>{members.error.message}</FormMessage>
      ) : (
        <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
          {members.data.map((m) => (
            <li key={m.user_id}>
              <div className="flex flex-wrap items-center justify-between gap-2 p-4">
                <div>
                  <p className="font-semibold">{m.full_name}</p>
                  <p className="text-sm text-slate">{m.email}</p>
                </div>
                <div className="flex items-center gap-3">
                  <span className="text-sm">{roleLabels[m.role]}</span>
                  {canInvite && m.user_id !== me?.user.id && canAssign(actorRole, m.role) ? (
                    <button
                      type="button"
                      className="text-sm font-medium underline"
                      aria-expanded={open === m.user_id}
                      onClick={() => setOpen(open === m.user_id ? null : m.user_id)}
                    >
                      {open === m.user_id ? "Close" : "Manage access"}
                    </button>
                  ) : null}
                </div>
              </div>
              {open === m.user_id ? <MemberAccess key={m.role} member={m} actorRole={actorRole} /> : null}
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
              {(Object.keys(roleLabels) as Role[]).filter((r) => canAssign(actorRole, r)).map((r) => (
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
