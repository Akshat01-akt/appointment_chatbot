/** Shared entrance/exit for panels that open and close in place (forms, detail cards). Spread onto a motion element. */
export const drop = {
  initial: { opacity: 0, y: -12, scale: 0.98 },
  animate: { opacity: 1, y: 0, scale: 1 },
  exit: { opacity: 0, y: -8, scale: 0.98 },
  transition: { type: "spring", stiffness: 320, damping: 28 },
} as const;
