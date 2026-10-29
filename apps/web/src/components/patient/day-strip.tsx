import type { Day } from "@/lib/patient-time";

export function DayStrip({
  days,
  selected,
  isOpen,
  onSelect,
}: {
  days: Day[];
  selected?: string;
  isOpen: (weekday: number) => boolean;
  onSelect: (ymd: string) => void;
}) {
  return (
    <div role="group" aria-label="Choose a day" className="-mx-1 flex snap-x gap-2 overflow-x-auto px-1 pb-3 pt-1">
      {days.map((d) => {
        const open = isOpen(d.weekday);
        const active = selected === d.ymd;
        return (
          <button
            key={d.ymd}
            type="button"
            disabled={!open}
            aria-pressed={active}
            onClick={() => onSelect(d.ymd)}
            className={`flex w-16 shrink-0 snap-start flex-col items-center rounded-2xl border px-2 py-2.5 transition-all duration-200 ${
              active
                ? "-translate-y-0.5 border-booked bg-booked text-on-booked shadow-md"
                : open
                  ? "border-line bg-surface hover:-translate-y-0.5 hover:border-booked"
                  : "cursor-not-allowed border-dashed border-line bg-transparent opacity-50"
            }`}
          >
            <span className={`text-xs ${active ? "opacity-90" : "text-slate"}`}>{d.label}</span>
            <span className="font-display text-xl font-bold leading-tight">{d.dayOfMonth}</span>
            <span className={`text-xs ${active ? "opacity-90" : "text-slate"}`}>{open ? d.month : "Off"}</span>
          </button>
        );
      })}
    </div>
  );
}
