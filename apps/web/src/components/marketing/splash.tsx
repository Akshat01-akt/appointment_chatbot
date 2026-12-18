"use client";

import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

// Plays once per visit: a client-side move between pages never replays it.
let played = false;

const word = "AI Receptionist".split("");

export function Splash() {
  const [show, setShow] = useState(() => !played);
  const calm = useReducedMotion();

  useEffect(() => {
    if (!show) return;
    played = true;
    const timer = setTimeout(() => setShow(false), calm ? 600 : 2700);
    return () => clearTimeout(timer);
  }, [show, calm]);

  return (
    <AnimatePresence>
      {show ? (
        <motion.div
          key="splash"
          aria-hidden
          className="fixed inset-0 z-50 grid place-items-center overflow-hidden bg-bg"
          exit={{ clipPath: "inset(0 0 100% 0)", transition: { duration: 0.8, ease: [0.76, 0, 0.24, 1] } }}
          initial={{ clipPath: "inset(0 0 0% 0)" }}
        >
          <motion.span
            className="absolute h-[60vmin] w-[60vmin] rounded-full bg-booked/15 blur-3xl"
            initial={{ scale: 0.4, opacity: 0 }}
            animate={{ scale: 1.2, opacity: 1 }}
            transition={{ duration: 2.2, ease: "easeOut" }}
          />
          <div className="relative flex flex-col items-center gap-6 px-6 text-center">
            <div className="relative grid h-24 w-24 place-items-center">
              <svg viewBox="0 0 100 100" className="absolute inset-0 h-full w-full -rotate-90">
                <motion.circle
                  cx="50" cy="50" r="46" fill="none" stroke="var(--booked)" strokeWidth="3" strokeLinecap="round"
                  initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 1.2, ease: "easeInOut" }}
                />
              </svg>
              <motion.span
                className="grid h-16 w-16 place-items-center rounded-2xl bg-btn text-on-btn"
                initial={{ scale: 0, rotate: -40 }} animate={{ scale: 1, rotate: 0 }}
                transition={{ delay: 0.5, type: "spring", stiffness: 260, damping: 16 }}
              >
                <svg viewBox="0 0 16 16" className="h-8 w-8" fill="none" stroke="currentColor" strokeWidth="2">
                  <motion.path
                    d="M3 8.5l3.2 3L13 4.5" strokeLinecap="round" strokeLinejoin="round"
                    initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ delay: 0.9, duration: 0.5 }}
                  />
                </svg>
              </motion.span>
            </div>
            <p className="font-display text-3xl font-bold tracking-tight sm:text-4xl">
              {word.map((ch, i) => (
                <motion.span
                  key={i}
                  className="inline-block whitespace-pre"
                  initial={{ y: 24, opacity: 0 }} animate={{ y: 0, opacity: 1 }}
                  transition={{ delay: 1 + i * 0.04, duration: 0.45, ease: "easeOut" }}
                >
                  {ch}
                </motion.span>
              ))}
            </p>
            <motion.p
              className="text-slate"
              initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 1.7, duration: 0.6 }}
            >
              Every message answered. Every slot filled.
            </motion.p>
            <span className="h-0.5 w-40 overflow-hidden rounded-full bg-line">
              <motion.span
                className="block h-full origin-left bg-booked"
                initial={{ scaleX: 0 }} animate={{ scaleX: 1 }} transition={{ duration: 2.2, ease: "easeInOut" }}
              />
            </span>
          </div>
        </motion.div>
      ) : null}
    </AnimatePresence>
  );
}
