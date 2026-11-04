"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Loading } from "@/components/ui/loading";
import { ApiError, api } from "@/lib/api";
import { useMe, useOrganization, useVoiceCall, useVoiceCalls, useVoiceLines } from "@/lib/queries";
import { formatDateTime } from "@/lib/time";
import { canWrite } from "@/lib/types";
import type { VoiceCallRow } from "@/lib/types";

const languages = { en: "English", hi: "Hindi" } as const;

const statusText: Record<VoiceCallRow["status"], string> = {
  in_progress: "In progress",
  completed: "Completed",
  handoff: "Passed to front desk",
  emergency: "Emergency script",
};

function duration(seconds: number) {
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function Lines({ editable }: { editable: boolean }) {
  const lines = useVoiceLines();
  const queryClient = useQueryClient();
  const [number, setNumber] = useState("");
  const [transfer, setTransfer] = useState("");
  const [language, setLanguage] = useState<"en" | "hi">("en");
  const [error, setError] = useState<string | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["voice-lines"] });
  const onError = (e: unknown) => setError(e instanceof ApiError ? e.message : "Something went wrong.");
  const add = useMutation({
    mutationFn: () => api("/voice/lines", { body: { phone_number: number, transfer_number: transfer || null, language } }),
    onSuccess: () => { setNumber(""); setTransfer(""); setError(null); refresh(); },
    onError,
  });
  const patch = useMutation({
    mutationFn: (v: { id: string; body: Record<string, unknown> }) => api(`/voice/lines/${v.id}`, { method: "PATCH", body: v.body }),
    onSuccess: refresh,
    onError,
  });
  const remove = useMutation({
    mutationFn: (id: string) => api(`/voice/lines/${id}`, { method: "DELETE" }),
    onSuccess: refresh,
    onError,
  });

  return (
    <section aria-labelledby="lines-h" className="panel grid gap-4 p-5">
      <h2 id="lines-h" className="text-lg font-semibold">Phone numbers</h2>
      <p className="text-sm text-slate">
        Patients who call these numbers talk to your receptionist. Calls are not recorded unless you turn recording on, and every caller hears that they are speaking with an AI assistant.
      </p>
      {lines.isPending ? <Loading className="text-slate">Loading…</Loading> : null}
      {lines.data?.length === 0 ? <p className="text-sm text-slate">No phone number connected yet.</p> : null}
      <ul className="grid gap-2">
        {lines.data?.map((l, i) => (
          <motion.li
            key={l.id}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.35, delay: i * 0.06, ease: [0.2, 0.7, 0.2, 1] }}
            className="glow flex flex-wrap items-center justify-between gap-3 rounded-md border border-line p-3"
          >
            <span className="flex items-center gap-3">
              <span aria-hidden className="line-icon" data-live={l.is_active || undefined}>☎</span>
              <span>
              <span className="font-semibold">{l.phone_number}</span>
              <span className="ml-2 text-sm text-slate">{languages[l.language]}</span>
              <span className="block text-sm text-slate">
                {l.transfer_number ? `Front desk: ${l.transfer_number}` : "No front desk number: callers who need a person are told the team will call back"}
              </span>
              </span>
            </span>
            {editable ? (
              <span className="flex flex-wrap items-center gap-2">
                <label className="flex items-center gap-2 text-sm">
                  Language
                  <select aria-label={`Language for ${l.phone_number}`} value={l.language} className="rounded-md border border-line bg-surface px-2 py-1.5"
                    onChange={(e) => patch.mutate({ id: l.id, body: { language: e.target.value } })}>
                    {Object.entries(languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
                  </select>
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input type="checkbox" checked={l.recording_enabled} onChange={(e) => patch.mutate({ id: l.id, body: { recording_enabled: e.target.checked } })} />
                  Recording
                </label>
                <Button size="sm" variant="secondary" onClick={() => patch.mutate({ id: l.id, body: { is_active: !l.is_active } })}>
                  {l.is_active ? "Pause" : "Resume"}
                </Button>
                <Button size="sm" variant="danger-outline" onClick={() => remove.mutate(l.id)}>Remove</Button>
              </span>
            ) : null}
          </motion.li>
        ))}
      </ul>
      {editable ? (
        <form className="grid gap-3 sm:grid-cols-[1fr_1fr_auto_auto] sm:items-end" onSubmit={(e) => { e.preventDefault(); add.mutate(); }}>
          <Field id="line-number" label="Clinic phone number" placeholder="+918012345678" value={number} onChange={(e) => setNumber(e.target.value)} required />
          <Field id="line-transfer" label="Front desk number (optional)" placeholder="+918099999999" value={transfer} onChange={(e) => setTransfer(e.target.value)} />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="line-language" className="text-sm font-medium">Language</label>
            <select id="line-language" value={language} onChange={(e) => setLanguage(e.target.value as "en" | "hi")}
              className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm">
              {Object.entries(languages).map(([id, name]) => <option key={id} value={id}>{name}</option>)}
            </select>
          </div>
          <Button type="submit" disabled={add.isPending}>Add number</Button>
        </form>
      ) : null}
      {error ? <FormMessage>{error}</FormMessage> : null}
    </section>
  );
}

function Transcript({ id }: { id: string }) {
  const call = useVoiceCall(id);
  if (call.isPending) return <Loading className="p-3 text-slate">Loading…</Loading>;
  if (call.isError) return <FormMessage>{call.error.message}</FormMessage>;
  return (
    <ol className="grid gap-2 p-3 text-sm">
      {call.data.messages.map((m, i) => (
        <motion.li key={m.id} initial={{ opacity: 0, x: -10 }} animate={{ opacity: 1, x: 0 }} transition={{ duration: 0.25, delay: Math.min(i, 12) * 0.04 }}>
          <span className="font-semibold">{m.role === "customer" ? "Caller" : m.role === "staff" ? "Staff" : "Receptionist"}: </span>
          {m.content}
        </motion.li>
      ))}
    </ol>
  );
}

export default function CallsPage() {
  const org = useOrganization();
  const role = useMe().data?.memberships[0]?.role;
  const calls = useVoiceCalls();
  const [open, setOpen] = useState<string | null>(null);
  const timeZone = org.data?.timezone ?? "UTC";

  return (
    <>
      <PageHeader title="Calls" description="Phone numbers patients can call, and a log of every call with its transcript." />
      <div className="grid gap-4">
        <Lines editable={canWrite(role, "organization")} />
        <section aria-labelledby="log-h" className="panel overflow-hidden">
          <div className="flex flex-wrap items-baseline justify-between gap-2 p-5 pb-3">
            <h2 id="log-h" className="text-lg font-semibold">Call log</h2>
            {calls.data ? <p className="text-sm text-slate">{calls.data.minutes_this_month} call minutes this month</p> : null}
          </div>
          {calls.isPending ? <Loading className="p-5 text-slate">Loading…</Loading> : null}
          {calls.isError ? <div className="p-5"><FormMessage>{calls.error.message}</FormMessage></div> : null}
          {calls.data?.calls.length === 0 ? <p className="p-5 pt-0 text-sm text-slate">No calls yet.</p> : null}
          <ul className="divide-y divide-line">
            {calls.data?.calls.map((c, i) => (
              <motion.li
                key={c.id}
                initial={{ opacity: 0, x: -14 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ duration: 0.3, delay: Math.min(i, 10) * 0.04, ease: [0.2, 0.7, 0.2, 1] }}
              >
                <button type="button" aria-expanded={open === c.id} onClick={() => setOpen(open === c.id ? null : c.id)}
                  className="flex w-full flex-wrap items-center justify-between gap-2 p-4 text-left transition-colors hover:bg-booked-soft/30">
                  <span className="flex items-center gap-2 font-semibold">
                    <span aria-hidden className="call-dot" data-status={c.status} />
                    {c.caller_number}
                  </span>
                  <span className="text-sm text-slate">{formatDateTime(c.started_at, timeZone)} · {duration(c.duration_seconds)} · {statusText[c.status]}</span>
                </button>
                <AnimatePresence initial={false}>
                  {open === c.id ? (
                    <motion.div
                      key="transcript"
                      initial={{ height: 0, opacity: 0 }}
                      animate={{ height: "auto", opacity: 1 }}
                      exit={{ height: 0, opacity: 0 }}
                      transition={{ duration: 0.3, ease: [0.2, 0.7, 0.2, 1] }}
                      className="overflow-hidden"
                    >
                      <Transcript id={c.id} />
                    </motion.div>
                  ) : null}
                </AnimatePresence>
              </motion.li>
            ))}
          </ul>
        </section>
      </div>
    </>
  );
}
