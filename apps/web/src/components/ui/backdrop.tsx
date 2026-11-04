import { AnimatedBackground } from "@/components/animations/AnimatedBackground";

export function Backdrop({ className = "" }: { className?: string }) {
  return (
    <div aria-hidden className={`backdrop ${className}`}>
      <span />
      <span />
      <span />
      <AnimatedBackground />
    </div>
  );
}
