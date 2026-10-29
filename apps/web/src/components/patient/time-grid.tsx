import { periodOf, type Period } from "@/lib/patient-time";
import type { Slot } from "@/lib/patient-types";
import { formatTime } from "@/lib/time";

const order: Period[] = ["Morning", "Afternoon", "Evening"];

export function TimeGrid({
  slots,
  timeZone,
  selected,
  loading,
  failed,
  onSelect,
}: {
  slots: Slot[] | undefined;
  timeZone: string;
  selected?: string;
  loading: boolean;
  failed: boolean;
  onSelect: (startAt: string) => void;
}) {
  if (loading) {
    return (
      <p role="status" className="rounded-xl bg-bg px-4 py-6 text-center text-sm text-slate">
        Finding free times…
      </p>
    );
  }
  if (failed) {
    return (
      <p role="alert" className="rounded-xl bg-danger/10 px-4 py-4 text-center text-sm text-danger">
        We couldn&apos;t load the times. Pick the day again to retry.
      </p>
    );
  }
  const starts = [...new Set((slots ?? []).map((s) => s.start_at))].sort();
  if (starts.length === 0) {
    return (
      <p className="rounded-xl bg-bg px-4 py-6 text-center text-sm text-slate">
        No free times this day. Try another day.
      </p>
    );
  }
  let index = 0;
  return (
    <div className="space-y-4">
      {order.map((period) => {
        const group = starts.filter((s) => periodOf(s, timeZone) === period);
        if (group.length === 0) return null;
        return (
          <div key={period}>
            <h3 className="mb-2 text-sm font-semibold text-slate">{period}</h3>
            <div className="flex flex-wrap gap-2">
              {group.map((start) => (
                <button
                  key={start}
                  type="button"
                  aria-pressed={selected === start}
                  onClick={() => onSelect(start)}
                  style={{ "--i": index++ } as React.CSSProperties}
                  className={`slot-in min-w-24 rounded-xl border px-3 py-2 text-sm font-medium transition-all duration-150 ${
                    selected === start
                      ? "scale-105 border-btn bg-btn text-on-btn shadow"
                      : "border-line bg-surface hover:-translate-y-0.5 hover:border-booked"
                  }`}
                >
                  {formatTime(start, timeZone)}
                </button>
              ))}
            </div>
          </div>
        );
      })}
    </div>
  );
}
