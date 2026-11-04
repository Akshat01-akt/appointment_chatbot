"use client";

import { motion } from "motion/react";
import { useId, useSyncExternalStore } from "react";

import { readTheme, setTheme, subscribeTheme, type Theme } from "@/lib/theme";

const options: { value: Theme; label: string; icon: React.ReactNode }[] = [
  {
    value: "light",
    label: "Light",
    icon: (
      <>
        <circle cx="12" cy="12" r="4" />
        <path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4" />
      </>
    ),
  },
  { value: "dark", label: "Dark", icon: <path d="M21 12.8A9 9 0 1111.2 3a7 7 0 009.8 9.8z" /> },
  {
    value: "system",
    label: "System",
    icon: (
      <>
        <rect x="3" y="4" width="18" height="12" rx="2" />
        <path d="M8 20h8M12 16v4" />
      </>
    ),
  },
];

/** Switches theme with a circular reveal growing from the clicked button (View Transitions API); plain switch elsewhere. */
function switchTheme(next: Theme, e: React.MouseEvent<HTMLElement>) {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reduce || !("startViewTransition" in document)) return setTheme(next);
  const r = e.currentTarget.getBoundingClientRect();
  const x = r.left + r.width / 2;
  const y = r.top + r.height / 2;
  const radius = Math.hypot(Math.max(x, innerWidth - x), Math.max(y, innerHeight - y));
  const t = (document as Document & { startViewTransition: (cb: () => void) => { ready: Promise<void> } }).startViewTransition(() => setTheme(next));
  t.ready
    .then(() =>
      document.documentElement.animate(
        { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
        { duration: 650, easing: "cubic-bezier(0.2, 0.7, 0.2, 1)", pseudoElement: "::view-transition-new(root)" },
      ),
    )
    .catch(() => {});
}

export function ThemeToggle({ className = "" }: { className?: string }) {
  const thumb = useId();
  const theme = useSyncExternalStore(subscribeTheme, readTheme, () => "system" as Theme);
  return (
    <div role="group" aria-label="Colour theme" className={`inline-flex rounded-full border border-line bg-surface p-0.5 ${className}`}>
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          aria-pressed={theme === o.value}
          aria-label={`${o.label} theme`}
          title={`${o.label} theme`}
          onClick={(e) => switchTheme(o.value, e)}
          className={`relative grid h-7 w-7 place-items-center rounded-full transition-colors ${
            theme === o.value ? "text-ink" : "text-slate hover:text-ink"
          }`}
        >
          {theme === o.value && (
            <motion.span layoutId={thumb} className="absolute inset-0 rounded-full bg-booked-soft shadow-sm" transition={{ type: "spring", stiffness: 400, damping: 28 }} />
          )}
          <motion.svg whileHover={{ rotate: 15, scale: 1.15 }} whileTap={{ scale: 0.9 }} viewBox="0 0 24 24" className="relative h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
            {o.icon}
          </motion.svg>
        </button>
      ))}
    </div>
  );
}
