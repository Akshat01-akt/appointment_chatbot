"use client";

import { motion } from "motion/react";

const lines = [
  { from: "patient", text: "Can I see Dr Rao on Friday evening?" },
  { from: "maya", text: "Yes. I have 5:30 pm or 6:15 pm free. Which suits you?" },
  { from: "patient", text: "5:30, please." },
  { from: "maya", text: "Booked for Friday at 5:30 pm. A confirmation is on its way." },
] as const;

/** A short looping-in conversation: the whole product in four lines. */
export function HeroChat() {
  return (
    <div className="relative mx-auto w-full max-w-sm">
      <motion.span
        aria-hidden
        className="absolute -inset-6 rounded-[2.5rem] bg-booked/15 blur-2xl"
        animate={{ opacity: [0.5, 1, 0.5] }}
        transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
      />
      <motion.div
        className="panel relative flex flex-col gap-3 rounded-3xl p-5"
        animate={{ y: [0, -8, 0] }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
      >
        <div className="flex items-center gap-2 border-b border-line pb-3">
          <span aria-hidden className="live-dot" data-state="published" />
          <span className="font-semibold">Maya</span>
          <span className="text-sm text-slate">Front desk</span>
        </div>
        {lines.map((line, i) => (
          <motion.p
            key={line.text}
            initial={{ opacity: 0, y: 14, scale: 0.95 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ delay: 3.2 + i * 1.1, duration: 0.5, ease: "easeOut" }}
            className={`max-w-[85%] rounded-2xl px-3.5 py-2 text-sm ${
              line.from === "maya"
                ? "self-start rounded-bl-sm bg-booked-soft"
                : "self-end rounded-br-sm bg-btn text-on-btn"
            }`}
          >
            {line.text}
          </motion.p>
        ))}
      </motion.div>
    </div>
  );
}
