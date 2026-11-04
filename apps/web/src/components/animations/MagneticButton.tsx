"use client";

import { motion, useSpring } from "motion/react";
import type { ReactNode } from "react";
import { useFinePointer } from "./use-fine-pointer";

/** Pulls its child a few pixels toward the cursor. Wrap a Button/LinkButton; the child stays fully clickable. */
export function MagneticButton({ children, strength = 0.3 }: { children: ReactNode; strength?: number }) {
  const enabled = useFinePointer();
  const x = useSpring(0, { stiffness: 250, damping: 18, mass: 0.3 });
  const y = useSpring(0, { stiffness: 250, damping: 18, mass: 0.3 });
  if (!enabled) return <>{children}</>;
  return (
    <motion.span
      className="inline-flex"
      style={{ x, y }}
      onPointerMove={(e) => {
        const r = e.currentTarget.getBoundingClientRect();
        x.set((e.clientX - (r.left + r.width / 2)) * strength);
        y.set((e.clientY - (r.top + r.height / 2)) * strength);
      }}
      onPointerLeave={() => {
        x.set(0);
        y.set(0);
      }}
    >
      {children}
    </motion.span>
  );
}
