"use client";

import { useEffect, useRef } from "react";
import { useFinePointer } from "./use-fine-pointer";

type P = { x: number; y: number; vx: number; vy: number; r: number; a: number };

/** A few dozen drifting motes that gently flee the cursor. Pauses when the tab is hidden. */
export function FloatingParticles({ count = 36 }: { count?: number }) {
  const ref = useRef<HTMLCanvasElement>(null);
  const enabled = useFinePointer();

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    if (!enabled || !canvas || !ctx) return;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    let w = 0;
    let h = 0;
    const size = () => {
      w = innerWidth;
      h = innerHeight;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    };
    size();
    const ps: P[] = Array.from({ length: count }, () => ({
      x: Math.random() * w,
      y: Math.random() * h,
      vx: (Math.random() - 0.5) * 0.25,
      vy: -0.1 - Math.random() * 0.3,
      r: 1 + Math.random() * 2,
      a: 0.25 + Math.random() * 0.5,
    }));
    let mx = -999;
    let my = -999;
    let frame = 0;
    const colour = () => getComputedStyle(document.documentElement).getPropertyValue("--booked").trim() || "#0b7a6b";
    let fill = colour();
    const themeObs = new MutationObserver(() => (fill = colour()));
    themeObs.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });

    const draw = () => {
      ctx.clearRect(0, 0, w, h);
      ctx.fillStyle = fill;
      for (const p of ps) {
        const dx = p.x - mx;
        const dy = p.y - my;
        const d2 = dx * dx + dy * dy;
        if (d2 < 14400) {
          const d = Math.sqrt(d2) || 1;
          p.x += (dx / d) * 1.6;
          p.y += (dy / d) * 1.6;
        }
        p.x += p.vx;
        p.y += p.vy;
        if (p.y < -10) { p.y = h + 10; p.x = Math.random() * w; }
        if (p.x < -10) p.x = w + 10;
        if (p.x > w + 10) p.x = -10;
        ctx.globalAlpha = p.a;
        ctx.beginPath();
        ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
        ctx.fill();
      }
      frame = requestAnimationFrame(draw);
    };
    const onMove = (e: PointerEvent) => { mx = e.clientX; my = e.clientY; };
    const onVis = () => {
      cancelAnimationFrame(frame);
      if (!document.hidden) frame = requestAnimationFrame(draw);
    };
    frame = requestAnimationFrame(draw);
    addEventListener("resize", size);
    addEventListener("pointermove", onMove, { passive: true });
    document.addEventListener("visibilitychange", onVis);
    return () => {
      cancelAnimationFrame(frame);
      themeObs.disconnect();
      removeEventListener("resize", size);
      removeEventListener("pointermove", onMove);
      document.removeEventListener("visibilitychange", onVis);
    };
  }, [enabled, count]);

  return enabled ? <canvas ref={ref} aria-hidden className="pointer-events-none absolute inset-0 h-full w-full" /> : null;
}
