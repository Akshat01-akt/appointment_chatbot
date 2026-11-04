"use client";

import { animate, useMotionValue, useMotionValueEvent, useReducedMotion } from "motion/react";
import { useEffect, useState } from "react";

/** Counts up to `value` once on mount and whenever it changes. Renders the final value at once under reduced motion. */
export function AnimatedNumber({ value }: { value: number }) {
  const reduce = useReducedMotion();
  const mv = useMotionValue(reduce ? value : 0);
  const [shown, setShown] = useState(reduce ? value : 0);
  useMotionValueEvent(mv, "change", (v) => setShown(Math.round(v)));
  useEffect(() => {
    if (reduce) {
      mv.set(value);
      return;
    }
    const c = animate(mv, value, { duration: 0.9, ease: [0.2, 0.7, 0.2, 1] });
    return () => c.stop();
  }, [value, reduce, mv]);
  return <>{shown}</>;
}
