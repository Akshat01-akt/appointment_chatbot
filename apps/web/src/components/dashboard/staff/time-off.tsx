"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { useTimeOff } from "@/lib/queries";
import { formatDateTime, zonedToUtc } from "@/lib/time";
import { Loading } from "@/components/ui/loading";

function parseLocal(value: string, timeZone: string): Date | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  return m ? zonedToUtc(+m[1], +m[2], +m[3], +m[4], +m[5], timeZone) : null;
}

export function TimeOff({ staffId, timeZone, canEdit }: { staffId: string; timeZone: string; canEdit: boolean }) {
  const list = useTimeOff(staffId);
  const queryClient = useQueryClient();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [reason, setReason] = useState("");
  const [error, setError] = useState<string | null>(null);

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["staff", staffId, "exceptions"] });
    queryClient.invalidateQueries({ queryKey: ["slots"] });
  };
  const add = useMutation({
    mutationFn: (body: { starts_at: string; ends_at: string; reason: string | null }) => api(`/staff/${staffId}/exceptions`, { body }),
    onSuccess: () => { setFrom(""); setTo(""); setReason(""); refresh(); },
    onError: (e) => setError(e instanceof ApiError ? (e.details?.map((d) => d.message).join(" ") ?? e.message) : "Could not save."),
  });
  const remove = useMutation({
    mutationFn: (id: string) => api(`/staff/${staffId}/exceptions/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
  });

  function submit() {
    setError(null);
    const start = parseLocal(from, timeZone);
    const end = parseLocal(to, timeZone);
    if (!start || !end) return setError("Choose when the time off starts and ends.");
    add.mutate({ starts_at: start.toISOString(), ends_at: end.toISOString(), reason: reason || null });
  }

  return (
    <div className="grid gap-4">
      {list.isPending ? <Loading className="text-slate">Loading time off…</Loading> : null}
      {list.data?.length === 0 ? <p className="text-sm text-slate">No time off scheduled.</p> : null}
      {list.data?.length ? (
        <ul className="divide-y divide-line rounded-lg border border-line bg-surface">
          {list.data.map((t) => (
            <li key={t.id} className="flex flex-wrap items-center justify-between gap-2 p-3 text-sm">
              <span>
                {formatDateTime(t.starts_at, timeZone)} to {formatDateTime(t.ends_at, timeZone)}
                {t.reason ? ` · ${t.reason}` : ""}
              </span>
              {canEdit ? (
                <button type="button" className="text-danger underline" onClick={() => remove.mutate(t.id)} aria-label="Remove time off">Remove</button>
              ) : null}
            </li>
          ))}
        </ul>
      ) : null}
      {canEdit ? (
        <div className="grid gap-3 sm:grid-cols-2">
          {error ? <div className="sm:col-span-2"><FormMessage>{error}</FormMessage></div> : null}
          <Field id={`off-from-${staffId}`} label="From" type="datetime-local" value={from} onChange={(e) => setFrom(e.target.value)} />
          <Field id={`off-to-${staffId}`} label="Until" type="datetime-local" value={to} onChange={(e) => setTo(e.target.value)} />
          <div className="sm:col-span-2">
            <Field id={`off-reason-${staffId}`} label="Reason (optional)" value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          <Button className="justify-self-start" onClick={submit} disabled={add.isPending}>
            {add.isPending ? "Saving…" : "Add time off"}
          </Button>
        </div>
      ) : null}
    </div>
  );
}
