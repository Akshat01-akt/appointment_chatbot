import { Button } from "@/components/ui/button";
import { formatPrice } from "@/lib/time";
import type { PatientService } from "@/lib/patient-types";

function Row({ label, value }: { label: string; value?: string }) {
  return (
    <div className="flex gap-3 border-t border-line py-3 text-sm first:border-t-0">
      <dt className="w-20 shrink-0 text-slate">{label}</dt>
      <dd key={value} className={value ? "swap-in font-semibold" : "text-slate"}>
        {value ?? "Not chosen yet"}
      </dd>
    </div>
  );
}

export function VisitSummary({
  service,
  doctor,
  when,
  ready,
  busy,
  error,
  onConfirm,
}: {
  service?: PatientService;
  doctor?: string;
  when?: string;
  ready: boolean;
  busy: boolean;
  error: React.ReactNode;
  onConfirm: () => void;
}) {
  return (
    <aside aria-label="Your visit" className={`panel stagger p-5 lg:sticky lg:top-24 ${ready ? "animated-border" : ""}`}>
      <h2 className="font-display text-lg font-bold">Your visit</h2>
      <dl className="mt-2">
        <Row label="Treatment" value={service ? `${service.name} · ${service.duration_minutes} min` : undefined} />
        <Row label="Doctor" value={service ? doctor : undefined} />
        <Row label="When" value={when} />
        <Row label="Cost" value={service ? formatPrice(service.price_minor, service.currency) : undefined} />
      </dl>
      {error ? (
        <div role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          {error}
        </div>
      ) : null}
      <Button className={`mt-4 w-full py-3 ${ready && !busy ? "cta-ready" : ""}`} disabled={!ready || busy} onClick={onConfirm}>
        {busy ? "Booking…" : "Confirm booking"}
      </Button>
      <p className="mt-3 text-center text-xs text-slate">
        {ready ? "Free to change or cancel until 24 hours before." : "Pick a time, then sign in with your email to confirm."}
      </p>
    </aside>
  );
}
