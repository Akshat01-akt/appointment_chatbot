"use client";

import { FloatingParticles } from "./FloatingParticles";

/** Layers on top of the CSS colour fields: parallax orbs, a light grid and drifting particles. */
export function AnimatedBackground() {
  return (
    <>
      <div className="backdrop-parallax" />
      <FloatingParticles />
    </>
  );
}
