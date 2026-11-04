"use client";

import { useMutation } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useRef, useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import type { PreviewReply } from "@/lib/types";

type Turn = { from: "you" | "receptionist"; text: string; trace?: PreviewReply["tool_trace"] };

function describe(entry: PreviewReply["tool_trace"][number]) {
  if (entry.event) return entry.event.replaceAll("_", " ");
  const failed = entry.error ? " (refused)" : "";
  return `${(entry.tool ?? "").replaceAll("_", " ")}${failed}`;
}

export function PreviewChat({ greeting, name }: { greeting: string; name: string }) {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [conversationId, setConversationId] = useState<string | null>(null);
  const [text, setText] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [status, setStatus] = useState<string>("ai");
  const endRef = useRef<HTMLDivElement>(null);

  const send = useMutation({
    mutationFn: (message: string) =>
      api<PreviewReply>("/receptionist/preview", {
        body: { message, conversation_id: conversationId ?? undefined },
      }),
    onSuccess: (r) => {
      setConversationId(r.conversation_id);
      setStatus(r.status);
      setTurns((t) => [...t, { from: "receptionist", text: r.reply, trace: r.tool_trace }]);
      requestAnimationFrame(() => endRef.current?.scrollIntoView({ block: "end" }));
    },
    onError: (e) => setError(e instanceof ApiError ? e.message : "Could not reach the receptionist."),
  });

  function submit(e: React.FormEvent) {
    e.preventDefault();
    const message = text.trim();
    if (!message || send.isPending) return;
    setError(null);
    setTurns((t) => [...t, { from: "you", text: message }]);
    setText("");
    send.mutate(message);
  }

  return (
    <section aria-label="Preview chat" className="flex h-[32rem] flex-col panel">
      <div className="flex items-center justify-between border-b border-line px-4 py-3">
        <h2 className="font-display text-lg font-bold">Try {name}</h2>
        <Button
          type="button"
          variant="secondary"
          size="sm"
          onClick={() => { setTurns([]); setConversationId(null); setStatus("ai"); setError(null); }}
        >
          Start over
        </Button>
      </div>
      <p className="border-b border-line bg-hold-soft px-4 py-2 text-sm text-hold">
        This chat uses your real services and calendar. Appointments booked here are real.
      </p>
      <div className="flex-1 space-y-3 overflow-y-auto p-4" aria-live="polite">
        <p className="max-w-[85%] rounded-lg border border-line bg-bg px-3 py-2 text-sm">{greeting}</p>
        {turns.map((t, i) => (
          <motion.div
            key={i}
            initial={{ opacity: 0, y: 12, scale: 0.92 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ type: "spring", stiffness: 400, damping: 28 }}
            style={{ transformOrigin: t.from === "you" ? "right bottom" : "left bottom" }}
            className={t.from === "you" ? "flex flex-col items-end" : "flex flex-col items-start"}
          >
            <p className={`max-w-[85%] rounded-lg px-3 py-2 text-sm ${t.from === "you" ? "bg-ink text-bg" : "border border-line bg-bg"}`}>
              {t.text}
            </p>
            {t.trace && t.trace.length > 0 ? (
              <details className="mt-1 max-w-[85%] text-xs text-slate">
                <summary className="cursor-pointer">What {name} did ({t.trace.length})</summary>
                <ul className="mt-1 list-disc pl-4">
                  {t.trace.map((entry, j) => <li key={j}>{describe(entry)}</li>)}
                </ul>
              </details>
            ) : null}
          </motion.div>
        ))}
        {send.isPending ? <p className="flex items-center gap-2 text-sm text-slate" role="status">{name} is typing… <span aria-hidden className="typing-dots"><i /><i /><i /></span></p> : null}
        {status === "human" ? <p className="text-sm text-hold">This conversation was handed to a team member.</p> : null}
        <div ref={endRef} />
      </div>
      {error ? <div className="px-4 pb-2"><FormMessage>{error}</FormMessage></div> : null}
      <form onSubmit={submit} className="flex gap-2 border-t border-line p-3">
        <label htmlFor="preview-message" className="sr-only">Message</label>
        <input
          id="preview-message"
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder="Ask a question or book a time"
          maxLength={1000}
          className="min-w-0 flex-1 rounded-md border border-line bg-surface px-3 py-2.5 text-sm"
        />
        <Button type="submit" disabled={send.isPending || !text.trim()}>Send</Button>
      </form>
    </section>
  );
}
