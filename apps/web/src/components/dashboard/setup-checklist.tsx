"use client";

import { useQueries } from "@tanstack/react-query";
import Link from "next/link";

import { api } from "@/lib/api";
import { useLocations, useReceptionist, useServices, useStaff } from "@/lib/queries";
import type { WeeklyRule } from "@/lib/types";

type Step = { key: string; title: string; hint: string; href: string; action: string; done: boolean };

/** What a new clinic still has to do before patients can book. Hidden once everything is done. */
export function SetupChecklist() {
  const locations = useLocations();
  const services = useServices();
  const staff = useStaff();
  const receptionist = useReceptionist();
  const activeStaff = staff.data?.filter((s) => s.is_active) ?? [];
  const hours = useQueries({
    queries: activeStaff.map((s) => ({
      queryKey: ["staff", s.id, "availability"],
      queryFn: () => api<{ rules: WeeklyRule[] }>(`/staff/${s.id}/availability`),
    })),
  });

  const loading = [locations, services, staff, receptionist].some((q) => q.isPending) || hours.some((q) => q.isPending);
  if (loading) return null;

  const steps: Step[] = [
    {
      key: "location",
      title: "Add your clinic's address and phone",
      hint: "Patients see these on the Contact page and in their reminders.",
      href: "/dashboard/settings",
      action: "Open settings",
      done: locations.data?.some((l) => l.address && l.phone) ?? false,
    },
    {
      key: "services",
      title: "Add what patients can book",
      hint: "A service has a name, how long it takes and a price.",
      href: "/dashboard/services",
      action: "Add a service",
      done: services.data?.some((s) => s.is_active) ?? false,
    },
    {
      key: "staff",
      title: "Add your doctors",
      hint: "Choose which services each doctor performs.",
      href: "/dashboard/staff",
      action: "Add a doctor",
      done: activeStaff.length > 0,
    },
    {
      key: "specialty",
      title: "Set a specialty for each doctor",
      hint: "Maya uses it to send patients to the right doctor.",
      href: "/dashboard/staff",
      action: "Set specialties",
      done: activeStaff.length > 0 && activeStaff.every((s) => s.specialty_id !== null),
    },
    {
      key: "hours",
      title: "Set working hours",
      hint: "Without hours a doctor has no free times to book.",
      href: "/dashboard/staff",
      action: "Set hours",
      done: hours.some((q) => (q.data?.rules.length ?? 0) > 0),
    },
    {
      key: "publish",
      title: "Publish your receptionist",
      hint: "Until then patients cannot open your booking page.",
      href: "/dashboard/receptionist",
      action: "Go to receptionist",
      done: receptionist.data?.status === "published",
    },
  ];
  const finished = steps.filter((s) => s.done).length;
  if (finished === steps.length) return null;
  const next = steps.find((s) => !s.done);

  return (
    <section aria-labelledby="setup" className="mb-6 rounded-lg border border-line bg-surface p-4">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="setup" className="font-display text-xl font-bold">Get ready for your first booking</h2>
        <p className="text-sm text-slate">{finished} of {steps.length} done</p>
      </div>
      <div
        role="progressbar"
        aria-label="Setup progress"
        aria-valuemin={0}
        aria-valuemax={steps.length}
        aria-valuenow={finished}
        className="mt-2 h-2 overflow-hidden rounded-full bg-line"
      >
        <div className="h-full bg-btn transition-all" style={{ width: `${(finished / steps.length) * 100}%` }} />
      </div>
      <ol className="mt-3 divide-y divide-line">
        {steps.map((s) => (
          <li key={s.key} data-done={s.done} className="flex flex-wrap items-center gap-3 py-3">
            <span
              aria-hidden
              className={`grid h-6 w-6 shrink-0 place-items-center rounded-full border text-xs font-bold ${s.done ? "border-btn bg-btn text-on-btn" : "border-line text-slate"}`}
            >
              {s.done ? "✓" : ""}
            </span>
            <div className="min-w-0 flex-1">
              <p className={`font-medium ${s.done ? "text-slate line-through" : ""}`}>
                {s.title}
                <span className="sr-only">{s.done ? " (done)" : " (to do)"}</span>
              </p>
              {s.done ? null : <p className="text-sm text-slate">{s.hint}</p>}
            </div>
            {s === next ? (
              <Link href={s.href} className="btn inline-flex items-center rounded-md bg-btn px-4 py-2 text-sm font-semibold text-on-btn hover:bg-btn-hover">
                {s.action}
              </Link>
            ) : s.done ? null : (
              <Link href={s.href} className="text-sm font-medium underline">{s.action}</Link>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
