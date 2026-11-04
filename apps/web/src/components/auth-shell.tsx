import { TiltCard } from "@/components/animations/TiltCard";
import { Backdrop } from "@/components/ui/backdrop";
import { ThemeToggle } from "@/components/theme-toggle";
import { Brand } from "@/components/ui/brand";

export function AuthShell({
  title,
  subtitle,
  children,
}: {
  title: string;
  subtitle: string;
  children: React.ReactNode;
}) {
  return (
    <main className="mx-auto flex min-h-screen w-full max-w-md flex-col justify-center px-4 py-10">
      <Backdrop />
      <div className="flex items-center justify-between">
        <Brand />
        <ThemeToggle />
      </div>
      <h1 className="rise mt-8 font-display text-3xl font-bold tracking-tight" style={{ "--d": 0 } as React.CSSProperties}>
        <span className="gradient-text">{title}</span>
      </h1>
      <p className="rise mt-2 text-slate" style={{ "--d": 1 } as React.CSSProperties}>{subtitle}</p>
      <div className="rise mt-6" style={{ "--d": 2 } as React.CSSProperties}>
        <TiltCard max={3} className="rounded-2xl">
          <div className="auth-card animated-border rounded-2xl bg-surface/80 p-6 shadow-lg backdrop-blur-md">{children}</div>
        </TiltCard>
      </div>
    </main>
  );
}

export function FormMessage({ children, tone = "error" }: { children: React.ReactNode; tone?: "error" | "success" }) {
  return (
    <p
      role={tone === "error" ? "alert" : "status"}
      className={`msg-in rounded-md px-3 py-2 text-sm ${tone === "error" ? "msg-error bg-danger/10 text-danger" : "bg-booked-soft text-ink"}`}
    >
      {children}
    </p>
  );
}
