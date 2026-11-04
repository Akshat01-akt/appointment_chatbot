"use client";

import { FormMessage } from "@/components/auth-shell";
import { useSlots } from "@/lib/queries";
import { formatTime } from "@/lib/time";
import type { Slot, StaffMember } from "@/lib/types";

/** Pick a real, currently open time from the availability API. */
export function SlotPicker({
  serviceId,
  date,
  staffId,
  staff,
  timeZone,
  selected,
  onSelect,
}: {
  serviceId: string | undefined;
  date: string | undefined;
  staffId?: string;
  staff: StaffMember[];
  timeZone: string;
  selected: Slot | null;
  onSelect: (slot: Slot) => void;
}) {
  const slots = useSlots(serviceId, date, staffId || undefined);
  if (!serviceId || !date) return <p className="text-sm text-slate">Choose a service and a date to see open times.</p>;
  if (slots.isPending) return <p className="text-sm text-slate" role="status">Checking open times…</p>;
  if (slots.isError) return <FormMessage>{slots.error.message}</FormMessage>;

  // With several people free at once, show each time once; the scheduler assigns someone.
  const times = staffId ? slots.data : [...new Map(slots.data.map((s) => [s.start_at, s])).values()];
  if (times.length === 0) {
    return <p className="rounded-md border border-dashed border-line p-3 text-sm text-slate">No open times that day. Try another date or person.</p>;
  }
  return (
    <div role="group" aria-label="Open times" className="flex flex-wrap gap-2">
      {times.map((s) => {
        const active = selected?.start_at === s.start_at;
        const who = staffId ? "" : ` (${staff.filter((m) => slots.data.some((x) => x.start_at === s.start_at && x.staff_id === m.id)).length} free)`;
        return (
          <button
            key={`${s.staff_id}-${s.start_at}`}
            type="button"
            aria-pressed={active}
            aria-label={`${formatTime(s.start_at, timeZone)}${who}`}
            onClick={() => onSelect(s)}
            className={`rounded-xl border px-3 py-1.5 text-sm font-medium transition-all duration-150 hover:-translate-y-0.5 active:scale-95 ${active ? "border-booked bg-booked text-on-booked shadow" : "border-line bg-surface hover:border-booked hover:bg-booked-soft"}`}
          >
            {formatTime(s.start_at, timeZone)}
          </button>
        );
      })}
    </div>
  );
}
