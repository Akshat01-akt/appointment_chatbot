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
      <Brand />
      <h1 className="mt-8 font-display text-3xl font-bold tracking-tight">{title}</h1>
      <p className="mt-2 text-slate">{subtitle}</p>
      <div className="mt-6">{children}</div>
    </main>
  );
}

export function FormMessage({ children, tone = "error" }: { children: React.ReactNode; tone?: "error" | "success" }) {
  return (
    <p
      role={tone === "error" ? "alert" : "status"}
      className={`rounded-md px-3 py-2 text-sm ${tone === "error" ? "bg-danger/10 text-danger" : "bg-booked-soft text-ink"}`}
    >
      {children}
    </p>
  );
}
