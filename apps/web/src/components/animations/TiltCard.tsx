"use client";

import { motion, useMotionTemplate, useMotionValue, useSpring } from "motion/react";
import type { ReactNode } from "react";
import { useFinePointer } from "./use-fine-pointer";

const SPRING = { stiffness: 220, damping: 20, mass: 0.4 };

/** Perspective tilt toward the cursor with a moving glare. Subtle on purpose (max ~6deg) so text stays readable. */
export function TiltCard({ children, className = "", max = 6 }: { children: ReactNode; className?: string; max?: number }) {
  const enabled = useFinePointer();
  const rx = useSpring(0, SPRING);
  const ry = useSpring(0, SPRING);
  const lift = useSpring(0, SPRING);
  const gx = useMotionValue(50);
  const gy = useMotionValue(50);
  const glare = useMotionTemplate`radial-gradient(420px circle at ${gx}% ${gy}%, color-mix(in srgb, var(--booked) 16%, transparent), transparent 60%)`;

  return (
    <div style={{ perspective: 1000 }} className={className}>
      <motion.div
        className="tilt relative h-full rounded-[inherit]"
        style={enabled ? { rotateX: rx, rotateY: ry, z: lift, transformStyle: "preserve-3d" } : undefined}
        onPointerMove={
          enabled
            ? (e) => {
                const r = e.currentTarget.getBoundingClientRect();
                const px = (e.clientX - r.left) / r.width;
                const py = (e.clientY - r.top) / r.height;
                ry.set((px - 0.5) * 2 * max);
                rx.set(-(py - 0.5) * 2 * max);
                gx.set(px * 100);
                gy.set(py * 100);
              }
            : undefined
        }
        onPointerEnter={enabled ? () => lift.set(18) : undefined}
        onPointerLeave={
          enabled
            ? () => {
                rx.set(0);
                ry.set(0);
                lift.set(0);
              }
            : undefined
        }
      >
        {children}
        {enabled && <motion.span aria-hidden className="tilt-glare" style={{ background: glare }} />}
      </motion.div>
    </div>
  );
}
