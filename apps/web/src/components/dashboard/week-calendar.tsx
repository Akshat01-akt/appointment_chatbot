"use client";

import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { AppointmentDetail } from "@/components/dashboard/calendar/appointment-detail";
import { BookingForm } from "@/components/dashboard/calendar/booking-form";
import { drop } from "@/components/animations/presets";
import { Button } from "@/components/ui/button";
import { useAppointments, useMe, useOrganization, useServices, useStaff } from "@/lib/queries";
import { addDays, formatTime, zonedParts, zonedToUtc } from "@/lib/time";
import { weekStart } from "@/lib/time";
import { canWrite } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

const dayNames = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
const firstHour = 7;
const lastHour = 21;
const rowHeight = 56; // px per hour

export function WeekCalendar() {
  const org = useOrganization();
  const timeZone = org.data?.timezone ?? "UTC";
  const role = useMe().data?.memberships[0]?.role;
  const canEdit = canWrite(role, "appointments");
  const staff = useStaff();
  const services = useServices();

  const [loadedAt] = useState(() => new Date()); // fixed per visit, keeps rendering pure
  const [weekOffset, setWeekOffsetRaw] = useState(0);
  const [direction, setDirection] = useState(1); // which way the grid slides on a week change
  const setWeekOffset = (next: number) => {
    setDirection(next >= weekOffset ? 1 : -1);
    setWeekOffsetRaw(next);
  };
  const [staffId, setStaffId] = useState("all");
  const [booking, setBooking] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);

  // Local Monday 00:00 to next Monday 00:00 in the business timezone.
  const monday = weekStart(new Date(), timeZone, weekOffset);
  const nextMonday = addDays(monday, 7);
  const from = zonedToUtc(monday.year, monday.month, monday.day, 0, 0, timeZone).toISOString();
  const to = zonedToUtc(nextMonday.year, nextMonday.month, nextMonday.day, 0, 0, timeZone).toISOString();
  const appointments = useAppointments(from, to);

  if (org.isPending || staff.isPending || services.isPending) return <Loading className="text-slate">Loading calendar…</Loading>;
  if (org.isError || staff.isError || services.isError) return <FormMessage>Could not load the calendar. Refresh to try again.</FormMessage>;

  const today = zonedParts(loadedAt, timeZone);
  const nowTop = (today.hour + today.minute / 60 - firstHour) * rowHeight;
  const hours = Array.from({ length: lastHour - firstHour }, (_, i) => firstHour + i);
  const visible = (appointments.data ?? []).filter(
    (a) => a.status === "confirmed" && (staffId === "all" || a.staff_id === staffId),
  );
  const selected = (appointments.data ?? []).find((a) => a.id === selectedId) ?? null;
  const label = `${new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" }).format(new Date(Date.UTC(monday.year, monday.month - 1, monday.day)))} to ${new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short" }).format(new Date(Date.UTC(nextMonday.year, nextMonday.month - 1, nextMonday.day - 1)))}`;

  return (
    <div className="grid gap-4">
      <div className="flex flex-wrap items-center gap-3">
        <Button variant="secondary" onClick={() => setWeekOffset(weekOffset - 1)} aria-label="Previous week">Previous</Button>
        <p className="min-w-40 text-center text-sm font-medium" aria-live="polite">{label}</p>
        <Button variant="secondary" onClick={() => setWeekOffset(weekOffset + 1)} aria-label="Next week">Next</Button>
        {weekOffset !== 0 ? <Button type="button" variant="ghost" size="sm" onClick={() => setWeekOffset(0)}>This week</Button> : null}
        <div className="ml-auto flex flex-wrap items-center gap-2">
          <label htmlFor="staff-filter" className="text-sm font-medium">Show</label>
          <select id="staff-filter" value={staffId} onChange={(e) => setStaffId(e.target.value)} className="rounded-md border border-line bg-surface px-3 py-2 text-sm">
            <option value="all">Everyone</option>
            {staff.data.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
          {canEdit ? <Button onClick={() => setBooking(true)}>New appointment</Button> : null}
        </div>
      </div>

      <AnimatePresence initial={false}>
        {booking ? (
          <motion.div key="booking" {...drop}>
            <BookingForm services={services.data} staff={staff.data} timeZone={timeZone} onDone={() => setBooking(false)} />
          </motion.div>
        ) : null}
        {selected ? (
          <motion.div key={`detail-${selected.id}`} {...drop}>
            <AppointmentDetail appointment={selected} staff={staff.data} timeZone={timeZone} canEdit={canEdit} onClose={() => setSelectedId(null)} />
          </motion.div>
        ) : null}
      </AnimatePresence>
      {appointments.isError ? <FormMessage>{appointments.error.message}</FormMessage> : null}

      <div className="overflow-x-auto panel">
        <motion.div
          key={weekOffset}
          initial={{ opacity: 0, x: direction * 36 }}
          animate={{ opacity: 1, x: 0 }}
          transition={{ duration: 0.35, ease: [0.2, 0.7, 0.2, 1] }}
          className="grid min-w-[44rem] grid-cols-[3.5rem_repeat(7,1fr)]"
        >
          <div />
          {dayNames.map((d, i) => {
            const day = addDays(monday, i);
            const isToday = day.year === today.year && day.month === today.month && day.day === today.day;
            return (
              <div key={d} className="border-b border-l border-line p-2 text-center text-sm font-medium">
                <span className={isToday ? "today-chip" : undefined} aria-current={isToday ? "date" : undefined}>
                  {d} {day.day}
                </span>
              </div>
            );
          })}
          <div>
            {hours.map((h) => (
              <div key={h} style={{ height: rowHeight }} className="pr-2 pt-1 text-right text-xs text-slate">
                {((h + 11) % 12) + 1}{h >= 12 ? "pm" : "am"}
              </div>
            ))}
          </div>
          {dayNames.map((d, di) => {
            const day = addDays(monday, di);
            const isToday = day.year === today.year && day.month === today.month && day.day === today.day;
            return (
              <div key={d} className={`cal-col relative border-l border-line ${isToday ? "cal-today" : ""}`}>
                {isToday && nowTop >= 0 && nowTop <= hours.length * rowHeight ? (
                  <span aria-hidden className="now-line" style={{ top: nowTop }} />
                ) : null}
                {hours.map((h) => <div key={h} style={{ height: rowHeight }} className="border-t border-line" />)}
                {visible
                  .filter((a) => {
                    const p = zonedParts(a.start_at, timeZone);
                    return p.year === day.year && p.month === day.month && p.day === day.day;
                  })
                  .map((a) => {
                    const p = zonedParts(a.start_at, timeZone);
                    const minutes = (new Date(a.end_at).getTime() - new Date(a.start_at).getTime()) / 60000;
                    return (
                      <motion.button
                        key={a.id}
                        type="button"
                        initial={{ opacity: 0, scale: 0.85 }}
                        animate={{ opacity: 1, scale: 1 }}
                        whileHover={{ scale: 1.04, zIndex: 5 }}
                        whileTap={{ scale: 0.97 }}
                        transition={{ type: "spring", stiffness: 380, damping: 26, delay: di * 0.04 }}
                        onClick={() => setSelectedId(a.id)}
                        aria-label={`${a.customer_name}, ${a.service_name}, ${formatTime(a.start_at, timeZone)}`}
                        style={{ top: (p.hour + p.minute / 60 - firstHour) * rowHeight, height: Math.max((minutes / 60) * rowHeight - 2, 24) }}
                        className={`appt absolute inset-x-1 overflow-hidden rounded-md px-2 py-1 text-left text-xs ${a.id === selectedId ? "bg-booked text-on-booked" : "bg-booked-soft text-ink"}`}
                      >
                        {minutes < 45 ? (
                          <p className="truncate"><span className="font-semibold">{a.customer_name}</span> · {a.service_name}</p>
                        ) : (
                          <>
                            <p className="font-semibold">{a.customer_name}</p>
                            <p>{a.service_name}</p>
                          </>
                        )}
                      </motion.button>
                    );
                  })}
              </div>
            );
          })}
        </motion.div>
      </div>
      {visible.length === 0 && appointments.isSuccess ? (
        <p className="text-sm text-slate">No appointments this week{canEdit ? ". Use New appointment to add one." : "."}</p>
      ) : null}
    </div>
  );
}
