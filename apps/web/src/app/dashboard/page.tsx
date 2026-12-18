"use client";

import { MayaInsights } from "@/components/dashboard/maya-insights";
import Link from "next/link";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { BookingLinkBar } from "@/components/dashboard/booking-link-bar";
import { PageHeader } from "@/components/dashboard/page-header";
import { SetupChecklist } from "@/components/dashboard/setup-checklist";
import { useAppointments, useMe, useOrganization, useServices, useStaff } from "@/lib/queries";
import { canWrite } from "@/lib/types";
import { addDays, formatDateTime, weekStart, zonedParts, zonedToUtc } from "@/lib/time";
import { Loading } from "@/components/ui/loading";
import { AnimatedNumber } from "@/components/animations/AnimatedNumber";
import { TiltCard } from "@/components/animations/TiltCard";

export default function OverviewPage() {
  const [loadedAt] = useState(() => new Date()); // fixed per visit, keeps rendering pure
  const org = useOrganization();
  const role = useMe().data?.memberships[0]?.role;
  const timeZone = org.data?.timezone ?? "UTC";
  const services = useServices();
  const staff = useStaff();

  // From the start of the local week to 8 weeks ahead: enough for "this week" and "coming up".
  const monday = weekStart(loadedAt, timeZone);
  const horizon = addDays(monday, 56);
  const from = zonedToUtc(monday.year, monday.month, monday.day, 0, 0, timeZone).toISOString();
  const to = zonedToUtc(horizon.year, horizon.month, horizon.day, 0, 0, timeZone).toISOString();
  const appointments = useAppointments(from, to);

  if (org.isPending || appointments.isPending || services.isPending || staff.isPending) {
    return <Loading className="text-slate">Loading your overview…</Loading>;
  }
  if (appointments.isError) return <FormMessage>{appointments.error.message}</FormMessage>;

  const now = loadedAt.getTime();
  const confirmed = appointments.data.filter((a) => a.status === "confirmed");
  const today = zonedParts(loadedAt, timeZone);
  const sameDay = (iso: string) => {
    const p = zonedParts(iso, timeZone);
    return p.year === today.year && p.month === today.month && p.day === today.day;
  };
  const nextMonday = zonedToUtc(...(Object.values(addDays(monday, 7)) as [number, number, number]), 0, 0, timeZone).getTime();
  const thisWeek = confirmed.filter((a) => new Date(a.start_at).getTime() < nextMonday);
  const upcoming = confirmed.filter((a) => new Date(a.end_at).getTime() > now).slice(0, 6);

  const stats = [
    { label: "Today", value: confirmed.filter((a) => sameDay(a.start_at)).length, note: "appointments" },
    { label: "This week", value: thisWeek.length, note: "appointments" },
    { label: "Services", value: services.data?.filter((s) => s.is_active).length ?? 0, note: "bookable" },
    { label: "Team", value: staff.data?.filter((s) => s.is_active).length ?? 0, note: "active staff" },
  ];

  return (
    <>
      <PageHeader title="Overview" description="What's booked and who's working." />
      {canWrite(role, "services") ? <SetupChecklist /> : null}
      <BookingLinkBar />
      <dl className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {stats.map((s, i) => (
          <div key={s.label} style={{ "--d": i } as React.CSSProperties} className="rise">
            <TiltCard className="h-full rounded-2xl">
              <div className="panel h-full p-4">
                <dt className="text-sm text-slate">{s.label}</dt>
                <dd className="mt-1 font-display text-4xl font-bold">
                  <AnimatedNumber value={s.value} />
                </dd>
                <dd className="mt-1 text-sm text-slate">{s.note}</dd>
              </div>
            </TiltCard>
          </div>
        ))}
      </dl>

      <section aria-labelledby="upcoming" className="mt-8 max-w-3xl">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 id="upcoming" className="font-display text-xl font-bold">Upcoming appointments</h2>
          <Link href="/dashboard/calendar" className="text-sm font-medium underline">Open calendar</Link>
        </div>
        {upcoming.length === 0 ? (
          <p className="rounded-lg border border-dashed border-line p-4 text-slate">
            Nothing booked yet. Add services, staff and their hours, then book the first appointment from the calendar.
          </p>
        ) : (
          <ul className="divide-y divide-line panel">
            {upcoming.map((a, i) => (
              <li key={a.id} style={{ "--d": i + 4 } as React.CSSProperties} className="rise row-hover flex flex-wrap items-center justify-between gap-2 p-4">
                <div>
                  <p className="font-semibold">{a.customer_name}</p>
                  <p className="text-sm text-slate">{a.service_name} with {a.staff_name}</p>
                </div>
                <p className="text-sm">{formatDateTime(a.start_at, timeZone)}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
      <MayaInsights />
    </>
  );
}
