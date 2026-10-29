"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { api, ApiError } from "@/lib/api";
import { useLocations, useStaff } from "@/lib/queries";
import { canAssign, type Member, type Role, roleLabels } from "@/lib/types";

const toggle = (ids: string[], id: string) => (ids.includes(id) ? ids.filter((x) => x !== id) : [...ids, id]);

/** Role, doctor profile, doctors and branches of one member. Choices are limited to what the caller can see. */
export function MemberAccess({ member, actorRole }: { member: Member; actorRole: Role | undefined }) {
  const queryClient = useQueryClient();
  const staff = useStaff();
  const locations = useLocations();
  const [role, setRole] = useState<Role>(member.role);
  const [staffId, setStaffId] = useState(member.staff_id ?? "");
  const [grants, setGrants] = useState(member.grant_staff_ids);
  const [branches, setBranches] = useState(member.location_ids);
  const [message, setMessage] = useState<{ tone: "success" | "error"; text: string } | null>(null);

  const done = {
    onSuccess: () => {
      setMessage({ tone: "success", text: "Saved." });
      queryClient.invalidateQueries({ queryKey: ["members"] });
    },
    onError: (error: Error) => setMessage({ tone: "error", text: error instanceof ApiError ? error.message : "Could not save." }),
  };
  const changeRole = useMutation({
    mutationFn: () => api(`/organizations/me/members/${member.user_id}/role`, { method: "PUT", body: { role } }),
    ...done,
  });
  const saveAccess = useMutation({
    mutationFn: () =>
      api(`/organizations/me/members/${member.user_id}/access`, {
        method: "PUT",
        body: { staff_id: staffId || null, grant_staff_ids: grants, location_ids: branches },
      }),
    ...done,
  });

  const id = (suffix: string) => `${member.user_id}-${suffix}`;
  const unrestricted = member.role === "owner" || member.role === "clinic_admin";
  const select = "rounded-md border border-line bg-surface px-3 py-2 text-sm";

  return (
    <div className="grid gap-5 border-t border-line p-4">
      {message ? <FormMessage tone={message.tone}>{message.text}</FormMessage> : null}

      <div className="flex flex-wrap items-end gap-3">
        <div className="flex flex-col gap-1.5">
          <label htmlFor={id("role")} className="text-sm font-medium">Role</label>
          <select id={id("role")} className={select} value={role} onChange={(e) => setRole(e.target.value as Role)}>
            {(Object.keys(roleLabels) as Role[]).filter((r) => canAssign(actorRole, r) || r === member.role).map((r) => (
              <option key={r} value={r}>{roleLabels[r]}</option>
            ))}
          </select>
        </div>
        <Button type="button" disabled={changeRole.isPending || role === member.role} onClick={() => changeRole.mutate()}>
          Change role
        </Button>
        {role !== member.role ? <p className="text-sm text-slate">Changing the role clears the doctor and branch choices below.</p> : null}
      </div>

      {unrestricted ? (
        <p className="text-sm text-slate">{roleLabels[member.role]}s can reach every doctor and branch.</p>
      ) : (
        <>
          <div className="flex flex-col gap-1.5">
            <label htmlFor={id("doctor")} className="text-sm font-medium">This login is the doctor</label>
            <select id={id("doctor")} className={`${select} max-w-xs`} value={staffId} onChange={(e) => setStaffId(e.target.value)}>
              <option value="">Not a doctor</option>
              {staff.data?.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
            </select>
          </div>
          <fieldset className="grid gap-2">
            <legend className="text-sm font-medium">Doctors they can work on</legend>
            {staff.data?.length === 0 ? <p className="text-sm text-slate">No doctors yet.</p> : null}
            {staff.data?.map((s) => (
              <label key={s.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={grants.includes(s.id)} onChange={() => setGrants(toggle(grants, s.id))} />
                {s.name}
              </label>
            ))}
          </fieldset>
          <fieldset className="grid gap-2">
            <legend className="text-sm font-medium">Branches</legend>
            {locations.data?.map((l) => (
              <label key={l.id} className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={branches.includes(l.id)} onChange={() => setBranches(toggle(branches, l.id))} />
                {l.name}
              </label>
            ))}
          </fieldset>
          <p className="text-sm text-slate">Someone with no doctors or branches ticked can&apos;t see any appointments yet.</p>
          <Button type="button" disabled={saveAccess.isPending} onClick={() => saveAccess.mutate()} className="justify-self-start">
            {saveAccess.isPending ? "Saving…" : "Save access"}
          </Button>
        </>
      )}
    </div>
  );
}
