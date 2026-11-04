"use client";

import { useEffect, useRef } from "react";
import { useFinePointer } from "./use-fine-pointer";

/**
 * One global pointer listener that drives every cursor effect:
 * - --px/--py (-1..1) on <html>: parallax for the background layers
 * - --mx/--my (px) on the hovered .panel / .glow: cursor lighting inside cards
 * - a soft spotlight and a trailing ring that grows over clickable things (native cursor stays)
 * Does nothing on touch devices or when reduced motion is requested.
 */
export function PointerEffects() {
  const enabled = useFinePointer();
  const spot = useRef<HTMLDivElement>(null);
  const ring = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!enabled) return;
    const root = document.documentElement;
    let tx = innerWidth / 2;
    let ty = innerHeight / 2;
    let rx = tx;
    let ry = ty;
    let frame = 0;

    const tick = () => {
      rx += (tx - rx) * 0.18;
      ry += (ty - ry) * 0.18;
      spot.current?.style.setProperty("transform", `translate3d(${tx}px, ${ty}px, 0)`);
      ring.current?.style.setProperty("transform", `translate3d(${rx}px, ${ry}px, 0)`);
      frame = Math.abs(tx - rx) + Math.abs(ty - ry) > 0.1 ? requestAnimationFrame(tick) : 0;
    };

    const onMove = (e: PointerEvent) => {
      tx = e.clientX;
      ty = e.clientY;
      root.style.setProperty("--px", String((tx / innerWidth) * 2 - 1));
      root.style.setProperty("--py", String((ty / innerHeight) * 2 - 1));
      const target = e.target instanceof Element ? e.target : null;
      const card = target?.closest<HTMLElement>(".panel, .glow");
      if (card) {
        const r = card.getBoundingClientRect();
        card.style.setProperty("--mx", `${e.clientX - r.left}px`);
        card.style.setProperty("--my", `${e.clientY - r.top}px`);
      }
      const hot = !!target?.closest("a, button, [role=button], input, select, textarea, summary");
      ring.current?.toggleAttribute("data-hot", hot);
      spot.current?.setAttribute("data-on", "");
      ring.current?.setAttribute("data-on", "");
      if (!frame) frame = requestAnimationFrame(tick);
    };
    const onLeave = () => {
      spot.current?.removeAttribute("data-on");
      ring.current?.removeAttribute("data-on");
    };

    addEventListener("pointermove", onMove, { passive: true });
    document.documentElement.addEventListener("pointerleave", onLeave);
    return () => {
      removeEventListener("pointermove", onMove);
      document.documentElement.removeEventListener("pointerleave", onLeave);
      cancelAnimationFrame(frame);
    };
  }, [enabled]);

  if (!enabled) return null;
  return (
    <>
      <div ref={spot} aria-hidden className="cursor-spot" />
      <div ref={ring} aria-hidden className="cursor-ring" />
    </>
  );
}
