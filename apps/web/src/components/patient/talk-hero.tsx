"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { ApiError } from "@/lib/api";
import { patientApi, patientKeys, useCatalog } from "@/lib/patient-api";
import {
  speak,
  speechSupport,
  startListening,
  stopSpeaking,
} from "@/lib/speech";

import { Bubble, fromHistory, load, storeKey, type Saved } from "./maya-panel";

type Mode = "idle" | "listening" | "thinking" | "speaking";

const STATUS: Record<Mode, string> = {
  idle: "",
  listening: "Listening… say what you need.",
  thinking: "Maya is thinking…",
  speaking: "Maya is speaking…",
};

const BUSY = "Maya is still answering. Try again in a moment.";

const noSubscribe = () => () => {};

export function TalkHero({ slug }: { slug: string }) {
  const queryClient = useQueryClient();
  const catalog = useCatalog(slug);
  const widget = useQuery({
    queryKey: ["patient", slug, "widget"],
    queryFn: patientApi(slug).widget,
    retry: false,
  });
  // Browser-only: false on the server and during hydration, then the real answer.
  const canTalk = useSyncExternalStore(
    noSubscribe,
    () => speechSupport().recognition,
    () => false,
  );
  const [saved, setSaved] = useState<Saved>({ lines: [], human: false });
  const [draft, setDraft] = useState("");
  const [mode, setMode] = useState<Mode>("idle");
  const [problem, setProblem] = useState<string | null>(null);
  const stopListen = useRef<(() => void) | null>(null);
  const savedRef = useRef(saved);
  const busy = useRef(false);
  const end = useRef<HTMLDivElement>(null);

  useEffect(() => {
    // The saved chat lives in the browser only, so it is restored after mount.
    const restored = load(slug);
    savedRef.current = restored;
    // eslint-disable-next-line react-hooks/set-state-in-effect
    setSaved(restored);
    return () => {
      stopListen.current?.();
      stopSpeaking();
    };
  }, [slug]);

  useEffect(() => {
    end.current?.scrollIntoView({ block: "end" });
  }, [saved.lines.length, mode]);

  function update(next: Saved) {
    savedRef.current = next;
    setSaved(next);
    try {
      sessionStorage.setItem(storeKey(slug), JSON.stringify(next));
    } catch {
      // Not saving is fine; the chat still works.
    }
  }

  // While a person has the chat, fetch their replies.
  useEffect(() => {
    if (!saved.human || !saved.token) return;
    const token = saved.token;
    const timer = setInterval(async () => {
      try {
        const rows = await patientApi(slug).history(token);
        if (rows.length !== savedRef.current.lines.length)
          update({ ...savedRef.current, lines: rows.map(fromHistory) });
      } catch {
        // A missed poll is harmless; the next one retries.
      }
    }, 5000);
    return () => clearInterval(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [saved.human, saved.token, slug]);

  async function send(text: string, byVoice: boolean) {
    const message = text.trim();
    if (!message) return;
    if (busy.current) {
      setProblem(BUSY);
      return;
    }
    busy.current = true;
    stopSpeaking();
    setProblem(null);
    setDraft("");
    setMode("thinking");
    const withMine = {
      ...savedRef.current,
      lines: [
        ...savedRef.current.lines,
        { id: crypto.randomUUID(), from: "me" as const, text: message },
      ],
    };
    update(withMine);
    let spoken = false;
    try {
      const reply = await patientApi(slug).chat(message, withMine.token);
      update({
        token: reply.conversation_token,
        human: reply.status === "human",
        lines: [
          ...withMine.lines,
          ...(reply.reply
            ? [
                {
                  id: crypto.randomUUID(),
                  from: "maya" as const,
                  text: reply.reply,
                },
              ]
            : []),
        ],
      });
      if (byVoice && reply.reply && speechSupport().synthesis) {
        spoken = true;
        setMode("speaking");
        speak(reply.reply, () => setMode("idle"));
      }
      // Maya may have booked, moved or cancelled a visit: refresh what the other pages show.
      await queryClient.invalidateQueries({
        queryKey: patientKeys.appointments(slug),
      });
      await queryClient.invalidateQueries({
        queryKey: ["patient", slug, "availability"],
      });
    } catch (error) {
      setProblem(
        error instanceof ApiError && error.status === 429
          ? "You're sending messages too quickly. Wait a moment and try again."
          : error instanceof ApiError && error.code === "message_too_long"
            ? error.message
            : "Maya can't answer right now. You can ask for a call back on the Contact page.",
      );
    } finally {
      busy.current = false;
      setProblem((p) => (p === BUSY ? null : p));
      if (!spoken) setMode("idle");
    }
  }

  function toggleTalk() {
    // Also covers a second tap before the microphone has started: stop, never start twice.
    if (stopListen.current) {
      stopListen.current();
      stopListen.current = null;
      setMode("idle");
      return;
    }
    stopSpeaking();
    setMode((m) => (m === "speaking" ? "idle" : m));
    setProblem(null);
    let over = false; // this round of listening already ended (even before start() returned)
    const round: { stop?: () => void } = {}; // stop is not known yet if start() fails at once
    round.stop = startListening(
      (text) => void send(text, true),
      (s) => {
        if (s === "listening") {
          setMode("listening");
          return;
        }
        over = true;
        if (stopListen.current === round.stop) stopListen.current = null;
        if (s === "idle") setMode((m) => (m === "listening" ? "idle" : m));
        else {
          setMode("idle");
          setProblem(
            s === "denied"
              ? "Maya can't use your microphone. Allow microphone access in your browser, or type your message below."
              : s === "silent"
                ? "I did not hear anything. Try again, or type below."
                : "Voice isn't working right now. You can type your message below.",
          );
        }
      },
    );
    if (!over) stopListen.current = round.stop;
  }

  const name = "Maya"; // the page and its Talk button are always Maya; the clinic only sets the greeting
  const greeting = widget.data?.greeting ?? "Hi! How can I help you today?";
  const doctors = catalog.data?.doctors ?? [];
  const listening = mode === "listening";

  return (
    <div className="mx-auto flex max-w-xl flex-col items-center text-center">
      <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
        How can we help you today?
      </h1>
      <p className="mt-2 text-slate">
        Tell {name} what you need and she&apos;ll find the right doctor and a
        time.
      </p>

      {canTalk ? (
        <button
          type="button"
          onClick={toggleTalk}
          aria-pressed={listening}
          className={`btn mt-8 inline-flex items-center gap-3 rounded-full px-10 py-5 font-display text-xl font-bold shadow-lg ${
            listening
              ? "bg-booked text-on-booked ring-4 ring-booked/30"
              : "bg-btn text-on-btn hover:bg-btn-hover"
          }`}
        >
          <svg
            viewBox="0 0 24 24"
            className="h-7 w-7"
            fill="none"
            stroke="currentColor"
            strokeWidth="2"
            strokeLinecap="round"
            strokeLinejoin="round"
            aria-hidden
          >
            <rect x="9" y="3" width="6" height="11" rx="3" />
            <path d="M5 11a7 7 0 0014 0M12 18v3" />
          </svg>
          {listening ? `Listening… tap to stop` : `Talk to ${name}`}
        </button>
      ) : null}

      <p role="status" className="mt-3 min-h-6 text-sm text-slate">
        {STATUS[mode]}
      </p>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          void send(draft, false);
        }}
        className="mt-2 w-full text-left"
      >
        <label
          htmlFor="talk-input"
          className="mb-1 block px-1 text-sm font-medium text-slate"
        >
          or type here
        </label>
        <div className="flex gap-2">
          <input
            id="talk-input"
            value={draft}
            onChange={(e) => {
              stopSpeaking();
              setMode((m) => (m === "speaking" ? "idle" : m));
              setDraft(e.target.value);
            }}
            maxLength={1000}
            placeholder="For example: I have a skin rash"
            autoComplete="off"
            className="min-w-0 flex-1 rounded-full border border-line bg-surface px-4 py-3 placeholder:text-slate"
          />
          <button
            type="submit"
            disabled={mode === "thinking" || !draft.trim()}
            className="btn rounded-full bg-btn px-5 py-3 font-semibold text-on-btn hover:bg-btn-hover disabled:opacity-50"
          >
            Send
          </button>
        </div>
      </form>

      {problem ? (
        <p
          role="alert"
          className="mt-3 w-full rounded-md bg-danger/10 px-3 py-2 text-left text-sm text-danger"
        >
          {problem}
        </p>
      ) : null}

      <div
        className="mt-6 flex w-full flex-col gap-2 text-left"
        aria-live="polite"
        aria-label={`Conversation with ${name}`}
      >
        {saved.lines.length > 0 ? (
          <Bubble line={{ id: "hello", from: "maya", text: greeting }} />
        ) : null}
        {saved.lines.map((l) => (
          <Bubble key={l.id} line={l} />
        ))}
        {saved.human ? (
          <p className="rounded-xl border border-dashed border-line px-3 py-2 text-sm text-slate">
            A team member has this chat. Keep this window open and their reply
            will appear here.
          </p>
        ) : null}
        <div ref={end} />
      </div>

      {doctors.length > 0 ? (
        <section className="mt-8 w-full text-left" aria-label="Our doctors">
          <h2 className="mb-2 text-sm font-semibold text-slate">Our doctors</h2>
          <ul className="flex flex-wrap gap-2">
            {doctors.map((d) => (
              <li
                key={d.id}
                className="rounded-xl border border-line bg-surface px-3 py-2 text-sm"
              >
                <span className="font-semibold">{d.name}</span>
                <span className="block text-xs text-slate">
                  {[d.specialty ?? d.title, ...d.qualifications]
                    .filter(Boolean)
                    .join(" · ")}
                </span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <Link
        href={`/book/${slug}?form=1`}
        className="mt-8 text-sm text-slate underline underline-offset-4 hover:text-ink"
      >
        Book without chat
      </Link>
    </div>
  );
}
