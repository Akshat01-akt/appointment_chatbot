"use client";

import { motion } from "motion/react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ApiError } from "@/lib/api";
import { patientApi, patientKeys, useFaqs } from "@/lib/patient-api";
import type { ChatMessage } from "@/lib/patient-types";

export type Line = { id: string; from: "me" | "maya" | "team"; text: string };
export type Saved = { token?: string; lines: Line[]; human: boolean };

export const storeKey = (slug: string) => `maya:${slug}`;

export function load(slug: string): Saved {
  try {
    const raw = sessionStorage.getItem(storeKey(slug));
    if (raw) return JSON.parse(raw) as Saved;
  } catch {
    // Private mode or corrupt data: start a fresh chat.
  }
  return { lines: [], human: false };
}

const roleToFrom = { customer: "me", assistant: "maya", staff: "team" } as const;
export const fromHistory = (m: ChatMessage): Line => ({ id: m.id, from: roleToFrom[m.role], text: m.content });

export function Bubble({ line }: { line: Line }) {
  const mine = line.from === "me";
  return (
    <motion.div
      initial={{ opacity: 0, y: 10, scale: 0.92 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 400, damping: 28 }}
      style={{ transformOrigin: mine ? "right bottom" : "left bottom" }}
      className={`flex flex-col ${mine ? "items-end" : "items-start"}`}
    >
      {line.from === "team" ? <span className="mb-0.5 px-1 text-xs font-medium text-slate">Team</span> : null}
      <p
        className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3 py-2 text-sm ${
          mine ? "rounded-br-md bg-btn text-on-btn" : line.from === "team" ? "rounded-bl-md bg-hold-soft text-ink" : "rounded-bl-md bg-booked-soft text-ink"
        }`}
      >
        {line.text}
      </p>
    </motion.div>
  );
}

export function MayaPanel({ slug, open, onClose }: { slug: string; open: boolean; onClose: () => void }) {
  const queryClient = useQueryClient();
  const faqs = useFaqs(slug);
  const widget = useQuery({ queryKey: ["patient", slug, "widget"], queryFn: patientApi(slug).widget, retry: false });
  // Created on the first open, so the saved chat (browser-only) never has to match the server render.
  const [saved, setSaved] = useState<Saved>(() => load(slug));
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const [openFaq, setOpenFaq] = useState<number | null>(null);
  const end = useRef<HTMLDivElement>(null);

  function update(next: Saved) {
    setSaved(next);
    try {
      sessionStorage.setItem(storeKey(slug), JSON.stringify(next));
    } catch {
      // Not saving is fine; the chat still works.
    }
  }

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [saved.lines.length, busy, open]);

  // While a person has the chat, fetch their replies.
  useEffect(() => {
    if (!open || !saved.human || !saved.token) return;
    const token = saved.token;
    const timer = setInterval(async () => {
      try {
        const rows = await patientApi(slug).history(token);
        setSaved((current) => {
          const lines = rows.map(fromHistory);
          if (lines.length === current.lines.length) return current;
          const next = { ...current, lines };
          try {
            sessionStorage.setItem(storeKey(slug), JSON.stringify(next));
          } catch {}
          return next;
        });
      } catch {
        // A missed poll is harmless; the next one retries.
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [open, saved.human, saved.token, slug]);

  async function send(text: string) {
    const message = text.trim();
    if (!message || busy) return;
    setProblem(null);
    setDraft("");
    setBusy(true);
    const mine: Line = { id: crypto.randomUUID(), from: "me", text: message };
    const withMine = { ...saved, lines: [...saved.lines, mine] };
    update(withMine);
    try {
      const reply = await patientApi(slug).chat(message, saved.token);
      update({
        token: reply.conversation_token,
        human: reply.status === "human",
        lines: [...withMine.lines, ...(reply.reply ? [{ id: crypto.randomUUID(), from: "maya" as const, text: reply.reply }] : [])],
      });
      // Maya may have booked, moved or cancelled a visit: refresh what the pages show.
      await queryClient.invalidateQueries({ queryKey: patientKeys.appointments(slug) });
      await queryClient.invalidateQueries({ queryKey: ["patient", slug, "availability"] });
    } catch (error) {
      setProblem(
        error instanceof ApiError && error.status === 429
          ? "You're sending messages too quickly. Wait a moment and try again."
          : error instanceof ApiError && error.code === "message_too_long"
            ? error.message
            : "Maya can't answer right now. You can ask for a call back on the Contact page.",
      );
    } finally {
      setBusy(false);
    }
  }

  const name = widget.data?.receptionist_name ?? "Maya";
  const greeting = widget.data?.greeting ?? "Hi! How can I help you today?";
  if (!open && saved.lines.length === 0 && !saved.token) return null;

  return (
    <section
      role="dialog"
      aria-label={`Chat with ${name}`}
      aria-hidden={!open}
      hidden={!open}
      className="fixed inset-x-3 bottom-20 z-40 flex max-h-[min(40rem,calc(100dvh-7rem))] flex-col pop overflow-hidden rounded-2xl border border-line bg-surface shadow-2xl sm:inset-x-auto sm:right-5 sm:w-96"
    >
      <header className="flex items-center justify-between bg-booked px-4 py-3 text-on-booked">
        <div>
          <p className="font-display font-bold leading-tight">{name}</p>
          <p className="text-xs opacity-90">{widget.data?.business_name ?? "Virtual receptionist"}</p>
        </div>
        <button type="button" onClick={onClose} aria-label="Close chat" className="btn grid h-9 w-9 place-items-center rounded-full bg-white/15 transition-colors hover:bg-white/30">
          <svg viewBox="0 0 24 24" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" aria-hidden>
            <path d="M6 6l12 12M18 6L6 18" />
          </svg>
        </button>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-4 py-3">
        {faqs.data && faqs.data.length > 0 ? (
          <div className="mb-4">
            <h2 className="mb-2 text-sm font-semibold">Quick answers</h2>
            <ul className="divide-y divide-line rounded-xl border border-line">
              {faqs.data.map((f, i) => (
                <li key={f.question}>
                  <button
                    type="button"
                    aria-expanded={openFaq === i}
                    onClick={() => setOpenFaq(openFaq === i ? null : i)}
                    className="flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left text-sm font-medium hover:bg-bg"
                  >
                    {f.question}
                    <svg viewBox="0 0 24 24" className={`h-4 w-4 shrink-0 text-slate transition-transform ${openFaq === i ? "rotate-180" : ""}`} fill="none" stroke="currentColor" strokeWidth="2" aria-hidden>
                      <path d="M6 9l6 6 6-6" strokeLinecap="round" strokeLinejoin="round" />
                    </svg>
                  </button>
                  <div className="step-body" data-open={openFaq === i}>
                    <div className="overflow-hidden" inert={openFaq !== i}>
                      <p className="px-3 pb-3 text-sm text-slate">{f.answer}</p>
                    </div>
                  </div>
                </li>
              ))}
            </ul>
          </div>
        ) : null}

        <h2 className="mb-2 text-sm font-semibold">Chat with {name}</h2>
        <div className="flex flex-col gap-2" aria-live="polite">
          <Bubble line={{ id: "hello", from: "maya", text: greeting }} />
          {saved.lines.map((l) => (
            <Bubble key={l.id} line={l} />
          ))}
          {busy ? (
            <p className="swap-in w-fit rounded-2xl rounded-bl-md bg-booked-soft px-3 py-2 text-sm text-slate" role="status">
              {name} is typing…
            </p>
          ) : null}
          {saved.human ? (
            <p role="status" className="rounded-xl border border-dashed border-line px-3 py-2 text-sm text-slate">
              A team member has this chat. Keep this window open and their reply will appear here.
            </p>
          ) : null}
          {problem ? (
            <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
              {problem}
            </p>
          ) : null}
          <div ref={end} />
        </div>
      </div>

      <footer className="border-t border-line p-3">
        {!saved.human ? (
          <div className="mb-2 flex flex-wrap gap-2 text-xs">
            <button
              type="button"
              onClick={() => send("I'd like to book an appointment")}
              className="btn rounded-full border border-line bg-surface px-3 py-1.5 shadow-sm hover:border-booked hover:bg-booked-soft"
            >
              Book a visit
            </button>
            <button
              type="button"
              onClick={() => send("I'd like to talk to a person")}
              className="btn rounded-full border border-line bg-surface px-3 py-1.5 shadow-sm hover:border-booked hover:bg-booked-soft"
            >
              Talk to a person
            </button>
            <Link href={`/book/${slug}/contact`} className="btn rounded-full border border-line bg-surface px-3 py-1.5 shadow-sm hover:border-booked hover:bg-booked-soft">
              Contact page
            </Link>
          </div>
        ) : null}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(draft);
          }}
          className="flex gap-2"
        >
          <label htmlFor="maya-input" className="sr-only">
            Message
          </label>
          <input
            id="maya-input"
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            maxLength={1000}
            placeholder="Type your message"
            autoComplete="off"
            className="min-w-0 flex-1 rounded-full border border-line bg-bg px-4 py-2 text-sm placeholder:text-slate"
          />
          <button
            type="submit"
            disabled={busy || !draft.trim()}
            className="btn rounded-full bg-btn px-4 py-2 text-sm font-semibold text-on-btn hover:bg-btn-hover disabled:opacity-50"
          >
            Send
          </button>
        </form>
      </footer>
    </section>
  );
}
