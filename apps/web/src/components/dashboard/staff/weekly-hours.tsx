"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useWeeklyRules } from "@/lib/queries";
import { type WeeklyRule, weekdayNames } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

const hhmm = (t: string) => t.slice(0, 5);

function Editor({ staffId, initial, canEdit }: { staffId: string; initial: WeeklyRule[]; canEdit: boolean }) {
  const queryClient = useQueryClient();
  const [rules, setRules] = useState<WeeklyRule[]>(initial.map((r) => ({ ...r, start_time: hhmm(r.start_time), end_time: hhmm(r.end_time) })));
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  const save = useMutation({
    mutationFn: () =>
      api(`/staff/${staffId}/availability`, {
        method: "PUT",
        body: { rules: rules.map((r) => ({ ...r, start_time: `${r.start_time}:00`, end_time: `${r.end_time}:00` })) },
      }),
    onSuccess: () => {
      setSaved(true);
      queryClient.invalidateQueries({ queryKey: ["staff", staffId, "availability"] });
      queryClient.invalidateQueries({ queryKey: ["slots"] });
    },
    onError: (e) => setError(e instanceof ApiError ? (e.details?.map((d) => d.message).join(" ") ?? e.message) : "Could not save."),
  });

  const update = (index: number, patch: Partial<WeeklyRule>) => {
    setSaved(false);
    setRules((all) => all.map((r, i) => (i === index ? { ...r, ...patch } : r)));
  };

  return (
    <div className="grid gap-3">
      {error ? <FormMessage>{error}</FormMessage> : null}
      {saved ? <FormMessage tone="success">Weekly hours saved.</FormMessage> : null}
      {weekdayNames.map((name, weekday) => {
        const day = rules.map((r, index) => ({ r, index })).filter(({ r }) => r.weekday === weekday);
        return (
          <div key={name} className="grid gap-2 sm:grid-cols-[7rem_1fr] sm:items-start">
            <p className="py-2 text-sm font-medium">{name}</p>
            <div className="grid gap-2">
              {day.length === 0 ? <p className="py-2 text-sm text-slate">Not working</p> : null}
              {day.map(({ r, index }) => (
                <div key={index} className="flex flex-wrap items-center gap-2">
                  <input aria-label={`${name} start`} type="time" value={r.start_time} disabled={!canEdit} onChange={(e) => update(index, { start_time: e.target.value })} className="rounded-md border border-line bg-surface px-2 py-1.5 text-sm" />
                  <span className="text-slate">to</span>
                  <input aria-label={`${name} end`} type="time" value={r.end_time} disabled={!canEdit} onChange={(e) => update(index, { end_time: e.target.value })} className="rounded-md border border-line bg-surface px-2 py-1.5 text-sm" />
                  {canEdit ? (
                    <Button type="button" variant="danger-outline" size="sm" onClick={() => { setSaved(false); setRules((all) => all.filter((_, i) => i !== index)); }} aria-label={`Remove ${name} interval`}>
                      Remove
                    </Button>
                  ) : null}
                </div>
              ))}
              {canEdit ? (
                <Button type="button" variant="ghost" size="sm" className="justify-self-start" onClick={() => { setSaved(false); setRules((all) => [...all, { weekday, start_time: "09:00", end_time: "17:00" }]); }}>
                  {day.length ? "Add a split shift" : `Add hours for ${name}`}
                </Button>
              ) : null}
            </div>
          </div>
        );
      })}
      <p className="text-sm text-slate">A gap between two intervals on the same day is a break. Times are in your business timezone.</p>
      {canEdit ? (
        <Button className="justify-self-start" onClick={() => { setError(null); save.mutate(); }} disabled={save.isPending}>
          {save.isPending ? "Saving…" : "Save weekly hours"}
        </Button>
      ) : null}
    </div>
  );
}

export function WeeklyHours({ staffId, canEdit }: { staffId: string; canEdit: boolean }) {
  const rules = useWeeklyRules(staffId);
  if (rules.isPending) return <Loading className="text-slate">Loading hours…</Loading>;
  if (rules.isError) return <FormMessage>{rules.error.message}</FormMessage>;
  return <Editor staffId={staffId} initial={rules.data.rules} canEdit={canEdit} />;
}
