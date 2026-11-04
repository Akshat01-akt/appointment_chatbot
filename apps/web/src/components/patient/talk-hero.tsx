"use client";

import { useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";

import { LinkButton } from "@/components/ui/button";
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
  const end = useRef<HTMLDivElement>(null); // the scrolling message list
  const pinned = useRef(true); // the list is at the bottom (or has not been scrolled away)
  const chatting = saved.lines.length > 0;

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
    // A new message moves the list to the bottom; reading older ones is not interrupted otherwise.
    const list = end.current;
    if (list) list.scrollTop = list.scrollHeight;
    pinned.current = true;
  }, [saved.lines.length]);

  // While the list is at the bottom it stays there when its content grows (a stored thread
  // settling after load, the greeting arriving), without fighting a reader who scrolled up.
  useEffect(() => {
    const list = end.current;
    const content = list?.firstElementChild;
    if (!list || !content || !chatting) return;
    const observer = new ResizeObserver(() => {
      if (pinned.current) list.scrollTop = list.scrollHeight;
    });
    observer.observe(content);
    return () => observer.disconnect();
  }, [chatting]);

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

  const talkButton = canTalk ? (
    <button
      type="button"
      onClick={toggleTalk}
      aria-pressed={listening}
      aria-label={listening ? "Listening… tap to stop" : `Talk to ${name}`}
      className={`btn mic inline-flex shrink-0 items-center justify-center gap-3 rounded-full font-bold shadow-lg ${listening ? "mic-live" : ""} ${
        chatting ? "h-11 w-11" : "mt-8 px-10 py-5 font-display text-xl"
      } ${
        listening
          ? "bg-booked text-on-booked ring-4 ring-booked/30"
          : "bg-btn text-on-btn hover:bg-btn-hover"
      }`}
    >
      <svg
        viewBox="0 0 24 24"
        className={chatting ? "h-5 w-5" : "h-7 w-7"}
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
      {chatting
        ? null
        : listening
          ? "Listening… tap to stop"
          : `Talk to ${name}`}
    </button>
  ) : null;

  return (
    <div className="mx-auto flex h-[calc(100dvh-13rem)] min-h-[22rem] w-full max-w-xl flex-col">
      {chatting ? (
        <div className="flex items-center justify-between gap-3 pb-2">
          <h1 className="font-display text-xl font-bold">Chat with {name}</h1>
          <LinkButton href={`/book/${slug}?form=1`} variant="secondary" size="sm">
            Book without chat
          </LinkButton>
        </div>
      ) : null}

      <div
        ref={end}
        role="log"
        onScroll={(e) => {
          const el = e.currentTarget;
          pinned.current =
            el.scrollHeight - el.scrollTop - el.clientHeight < 40;
        }}
        aria-live="polite"
        aria-label={`Conversation with ${name}`}
        className="min-h-0 flex-1 overflow-y-auto"
      >
        {chatting ? (
          <div className="flex flex-col gap-2 py-2 text-left">
            <Bubble line={{ id: "hello", from: "maya", text: greeting }} />
            {saved.lines.map((l) => (
              <Bubble key={l.id} line={l} />
            ))}
            {saved.human ? (
              <p className="rounded-xl border border-dashed border-line px-3 py-2 text-sm text-slate">
                A team member has this chat. Keep this window open and their
                reply will appear here.
              </p>
            ) : null}
          </div>
        ) : (
          <div className="flex flex-col items-center text-center">
            <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
              <span className="gradient-text">How can we help you today?</span>
            </h1>
            <p className="mt-2 text-slate">
              Tell {name} what you need and she&apos;ll find the right doctor
              and a time.
            </p>
            {talkButton}
            {doctors.length > 0 ? (
              <section
                className="mt-8 w-full text-left"
                aria-label="Our doctors"
              >
                <h2 className="mb-2 text-sm font-semibold text-slate">
                  Our doctors
                </h2>
                <ul className="flex flex-wrap gap-2">
                  {doctors.map((d, i) => (
                    <motion.li
                      key={d.id}
                      initial={{ opacity: 0, y: 12, scale: 0.95 }}
                      animate={{ opacity: 1, y: 0, scale: 1 }}
                      whileHover={{ y: -3 }}
                      transition={{ type: "spring", stiffness: 300, damping: 24, delay: 0.3 + i * 0.07 }}
                      className="glow rounded-xl border border-line bg-surface px-3 py-2 text-sm"
                    >
                      <span className="font-semibold">{d.name}</span>
                      <span className="block text-xs text-slate">
                        {[d.specialty ?? d.title, ...d.qualifications]
                          .filter(Boolean)
                          .join(" · ")}
                      </span>
                    </motion.li>
                  ))}
                </ul>
              </section>
            ) : null}
            <LinkButton href={`/book/${slug}?form=1`} variant="secondary" className="mt-8">
              Book without chat
            </LinkButton>
          </div>
        )}
      </div>

      <div className="shrink-0 border-t border-line bg-bg/80 pt-2">
        <p role="status" className="min-h-6 text-center text-sm text-slate">
          {STATUS[mode]}
          {mode === "thinking" ? <span aria-hidden className="typing-dots ml-2 align-middle"><i /><i /><i /></span> : null}
        </p>
        {problem ? (
          <p
            role="alert"
            className="mb-2 w-full rounded-md bg-danger/10 px-3 py-2 text-left text-sm text-danger"
          >
            {problem}
          </p>
        ) : null}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void send(draft, false);
          }}
          className="w-full text-left"
        >
          <label
            htmlFor="talk-input"
            className={
              chatting
                ? "sr-only"
                : "mb-1 block px-1 text-sm font-medium text-slate"
            }
          >
            or type here
          </label>
          <div className="flex items-center gap-2">
            {chatting ? talkButton : null}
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
              className="btn rounded-full bg-btn px-6 py-3 font-semibold text-on-btn shadow-sm hover:bg-btn-hover disabled:opacity-50"
            >
              Send
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
