"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import { useConversation, useConversations } from "@/lib/queries";
import { formatDateTime } from "@/lib/time";
import type { ConversationStatus } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

const filters: { id: ConversationStatus | "all"; label: string }[] = [
  { id: "human", label: "Needs a person" },
  { id: "ai", label: "With the receptionist" },
  { id: "resolved", label: "Resolved" },
  { id: "all", label: "All" },
];
const badge: Record<ConversationStatus, string> = {
  human: "bg-hold-soft text-hold",
  ai: "bg-booked-soft text-ink",
  resolved: "bg-bg text-slate",
};
const badgeText: Record<ConversationStatus, string> = { human: "Needs a person", ai: "Receptionist", resolved: "Resolved" };

export function Inbox({ timeZone, canWrite }: { timeZone: string; canWrite: boolean }) {
  const [filter, setFilter] = useState<ConversationStatus | "all">("human");
  const [selected, setSelected] = useState<string | null>(null);
  const [reply, setReply] = useState("");
  const [error, setError] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const list = useConversations(filter);
  const detail = useConversation(selected);

  const refresh = () => {
    queryClient.invalidateQueries({ queryKey: ["conversations"] });
    queryClient.invalidateQueries({ queryKey: ["conversation", selected] });
  };
  const onError = (e: unknown) => setError(e instanceof ApiError ? e.message : "Something went wrong.");
  const send = useMutation({
    mutationFn: () => api(`/conversations/${selected}/messages`, { body: { content: reply } }),
    onSuccess: () => { setReply(""); refresh(); },
    onError,
  });
  const act = useMutation({
    mutationFn: (action: "resolve" | "return-to-assistant") => api(`/conversations/${selected}/${action}`, { method: "POST" }),
    onSuccess: refresh,
    onError,
  });

  return (
    <div className="grid gap-4">
      <div role="tablist" aria-label="Conversation filter" className="flex flex-wrap gap-2">
        {filters.map((f) => (
          <button key={f.id} role="tab" type="button" aria-selected={filter === f.id} onClick={() => { setFilter(f.id); setSelected(null); }}
            className={`rounded-md px-3 py-1.5 text-sm ${filter === f.id ? "bg-booked-soft font-semibold" : "text-slate hover:bg-surface"}`}>
            {f.label}
          </button>
        ))}
      </div>

      <div className="grid overflow-hidden rounded-lg border border-line bg-surface md:grid-cols-[19rem_1fr]">
        <div className="border-b border-line md:border-b-0 md:border-r">
          {list.isPending ? <Loading className="p-4 text-slate">Loading…</Loading> : null}
          {list.isError ? <div className="p-4"><FormMessage>{list.error.message}</FormMessage></div> : null}
          {list.data?.length === 0 ? (
            <p className="p-4 text-sm text-slate">
              {filter === "human" ? "Nothing is waiting for you." : "No conversations here yet. They appear when customers chat with your receptionist."}
            </p>
          ) : null}
          <ul className="divide-y divide-line">
            {list.data?.map((c) => (
              <li key={c.id}>
                <button type="button" onClick={() => { setSelected(c.id); setError(null); }} aria-current={c.id === selected ? "true" : undefined}
                  className={`w-full p-4 text-left ${c.id === selected ? "bg-bg" : "hover:bg-bg"}`}>
                  <span className="flex items-center justify-between gap-2">
                    <span className="truncate font-semibold">{c.customer_name ?? "Website visitor"}</span>
                    <span className={`shrink-0 rounded px-1.5 py-0.5 text-xs ${badge[c.status]}`}>{badgeText[c.status]}</span>
                  </span>
                  <span className="mt-1 block truncate text-sm text-slate">{c.preview}</span>
                  {c.handoff_reason && c.status === "human" ? <span className="mt-1 block truncate text-xs text-hold">{c.handoff_reason}</span> : null}
                </button>
              </li>
            ))}
          </ul>
        </div>

        <div className="flex min-h-[20rem] flex-col">
          {!selected ? (
            <p className="p-4 text-slate">Choose a conversation to read it.</p>
          ) : detail.isPending ? (
            <Loading className="p-4 text-slate">Loading…</Loading>
          ) : detail.isError ? (
            <div className="p-4"><FormMessage>{detail.error.message}</FormMessage></div>
          ) : (
            <>
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line px-4 py-3">
                <p className="text-sm text-slate">
                  {[detail.data.customer_name, detail.data.customer_email].filter(Boolean).join(" · ") || "Website visitor"}
                </p>
                {canWrite ? (
                  <div className="flex gap-3 text-sm">
                    {detail.data.status !== "ai" ? <button type="button" className="underline" onClick={() => act.mutate("return-to-assistant")}>Hand back to receptionist</button> : null}
                    {detail.data.status !== "resolved" ? <button type="button" className="underline" onClick={() => act.mutate("resolve")}>Mark resolved</button> : null}
                  </div>
                ) : null}
              </div>
              <div className="flex-1 space-y-2.5 overflow-y-auto p-4" aria-live="polite">
                {detail.data.messages.map((m) => (
                  <div key={m.id} className={m.role === "customer" ? "flex flex-col items-end" : "flex flex-col items-start"}>
                    <p className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${m.role === "customer" ? "bg-ink text-bg" : m.role === "staff" ? "bg-booked-soft" : "border border-line bg-bg"}`}>
                      {m.content}
                    </p>
                    <span className="mt-0.5 text-xs text-slate">
                      {m.role === "customer" ? "Customer" : m.role === "staff" ? "Team" : "Receptionist"} · {formatDateTime(m.created_at, timeZone)}
                    </span>
                  </div>
                ))}
              </div>
              {error ? <div className="px-4 pb-2"><FormMessage>{error}</FormMessage></div> : null}
              {canWrite ? (
                <form onSubmit={(e) => { e.preventDefault(); if (reply.trim()) { setError(null); send.mutate(); } }} className="flex gap-2 border-t border-line p-3">
                  <label htmlFor="staff-reply" className="sr-only">Your reply</label>
                  <input id="staff-reply" value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Reply as a team member" maxLength={2000} className="min-w-0 flex-1 rounded-md border border-line bg-surface px-3 py-2.5 text-sm" />
                  <Button type="submit" disabled={send.isPending || !reply.trim()}>Send</Button>
                </form>
              ) : null}
            </>
          )}
        </div>
      </div>
      {canWrite ? <p className="text-sm text-slate">Replying takes over from the receptionist. Use Hand back to receptionist when you&apos;re done.</p> : null}
    </div>
  );
}
