"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { patientApi, patientKeys, useCatalog, useMe, useMyAppointments } from "@/lib/patient-api";
import type { PatientAppointment } from "@/lib/patient-types";
import { formatDateTime, zonedParts } from "@/lib/time";

import { CodeSignIn } from "./code-sign-in";
import { RescheduleDialog } from "./reschedule-dialog";

const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const days = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

function Card({
  slug,
  a,
  timeZone,
  onMove,
}: {
  slug: string;
  a: PatientAppointment;
  timeZone: string;
  onMove: (a: PatientAppointment) => void;
}) {
  const queryClient = useQueryClient();
  const [asking, setAsking] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const p = zonedParts(a.start_at, timeZone);

  async function cancel() {
    setBusy(true);
    setError(null);
    try {
      await patientApi(slug).cancel(a.id);
      await queryClient.invalidateQueries({ queryKey: patientKeys.appointments(slug) });
      await queryClient.invalidateQueries({ queryKey: ["patient", slug, "availability"] });
    } catch (e) {
      setError(e instanceof ApiError && [403, 409].includes(e.status) ? e.message : "We couldn't cancel. Try again.");
      setAsking(false);
    } finally {
      setBusy(false);
    }
  }

  return (
    <li className="swap-in rounded-2xl border border-line bg-surface p-4">
      <div className="flex flex-wrap items-center gap-4">
        <div className="grid w-16 shrink-0 place-items-center rounded-xl bg-booked-soft py-2 text-center leading-tight">
          <span className="text-xs text-slate">{months[p.month - 1]}</span>
          <span className="font-display text-2xl font-bold">{p.day}</span>
          <span className="text-xs text-slate">{days[p.weekday]}</span>
        </div>
        <div className="min-w-0 flex-1">
          <p className="font-semibold">
            {a.service_name}
            <span
              className={`ml-2 rounded-full px-2 py-0.5 align-middle text-xs font-semibold ${
                a.status === "confirmed" ? "bg-booked-soft text-ink" : "bg-line text-slate"
              }`}
            >
              {a.status === "no_show" ? "Missed" : a.status[0].toUpperCase() + a.status.slice(1)}
            </span>
          </p>
          <p className="text-sm text-slate">
            {a.doctor_name} · {formatDateTime(a.start_at, timeZone)}
          </p>
        </div>
        {a.status === "confirmed" && a.can_change ? (
          asking ? (
            <div className="swap-in flex items-center gap-2" role="group" aria-label="Confirm cancelling">
              <span className="text-sm">Cancel this visit?</span>
              <Button type="button" disabled={busy} onClick={cancel} className="bg-danger! hover:bg-danger!">
                {busy ? "Cancelling…" : "Yes, cancel"}
              </Button>
              <Button type="button" variant="secondary" onClick={() => setAsking(false)}>
                Keep it
              </Button>
            </div>
          ) : (
            <div className="flex gap-2">
              <Button type="button" variant="secondary" onClick={() => onMove(a)}>
                Reschedule
              </Button>
              <Button type="button" variant="secondary" onClick={() => setAsking(true)}>
                Cancel
              </Button>
            </div>
          )
        ) : null}
      </div>
      {a.status === "confirmed" && !a.can_change ? (
        <p className="mt-3 text-sm text-slate">
          Online changes close 24 hours before a visit.{" "}
          <Link href={`/book/${slug}/contact`} className="font-semibold text-booked underline">
            Contact the clinic
          </Link>{" "}
          to change this one.
        </p>
      ) : null}
      {error ? (
        <p role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
    </li>
  );
}

export function AppointmentsView({ slug }: { slug: string }) {
  const queryClient = useQueryClient();
  const catalog = useCatalog(slug);
  const me = useMe(slug);
  const list = useMyAppointments(slug, Boolean(me.data));
  const [email, setEmail] = useState("");
  const [moving, setMoving] = useState<PatientAppointment | null>(null);
  const [now] = useState(() => Date.now()); // when this page was opened
  const timeZone = catalog.data?.clinic.timezone ?? "Asia/Kolkata";

  if (me.isPending) return <p role="status" className="py-10 text-center text-slate">Loading…</p>;

  if (!me.data) {
    return (
      <div className="mx-auto max-w-md">
        <h1 className="font-display text-3xl font-bold tracking-tight">My appointments</h1>
        <p className="mb-5 mt-2 text-slate">
          Sign in with the email you booked with to see, move or cancel your visits.
        </p>
        <CodeSignIn slug={slug} email={email} onEmailChange={setEmail} />
        <p className="mt-4 text-sm text-slate">
          No visits yet?{" "}
          <Link href={`/book/${slug}`} className="font-semibold text-booked underline">
            Book one
          </Link>
          .
        </p>
      </div>
    );
  }

  const all = list.data ?? [];
  const upcoming = all.filter((a) => a.status === "confirmed" && new Date(a.end_at).getTime() >= now);
  const earlier = all.filter((a) => !upcoming.includes(a)).reverse();

  return (
    <div>
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="font-display text-3xl font-bold tracking-tight">My appointments</h1>
          <p className="mt-1 text-sm text-slate">Signed in as {me.data.email}</p>
        </div>
        <button
          type="button"
          className="text-sm font-semibold text-booked underline"
          onClick={async () => {
            await patientApi(slug).logout();
            queryClient.removeQueries({ queryKey: patientKeys.appointments(slug) });
            await queryClient.invalidateQueries({ queryKey: patientKeys.me(slug) });
          }}
        >
          Sign out
        </button>
      </div>

      {list.isPending ? <p role="status" className="py-8 text-center text-slate">Loading your visits…</p> : null}
      {list.isError ? (
        <p role="alert" className="mt-6 rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          We couldn&apos;t load your visits. Refresh the page to try again.
        </p>
      ) : null}

      {list.data ? (
        <>
          <h2 className="mb-3 mt-8 font-semibold">Upcoming</h2>
          {upcoming.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-line px-6 py-10 text-center">
              <p className="font-semibold">No upcoming visits</p>
              <p className="mt-1 text-sm text-slate">Book one and it will show up here.</p>
              <Link
                href={`/book/${slug}`}
                className="btn mt-4 inline-flex rounded-md bg-btn px-4 py-2.5 text-sm font-semibold text-on-btn hover:bg-btn-hover"
              >
                Book a visit
              </Link>
            </div>
          ) : (
            <ul className="space-y-3">
              {upcoming.map((a) => (
                <Card key={a.id} slug={slug} a={a} timeZone={timeZone} onMove={setMoving} />
              ))}
            </ul>
          )}
          {earlier.length > 0 ? (
            <>
              <h2 className="mb-3 mt-8 font-semibold">Earlier and cancelled</h2>
              <ul className="space-y-3 opacity-80">
                {earlier.map((a) => (
                  <Card key={a.id} slug={slug} a={a} timeZone={timeZone} onMove={setMoving} />
                ))}
              </ul>
            </>
          ) : null}
        </>
      ) : null}

      <RescheduleDialog slug={slug} appointment={moving} onClose={() => setMoving(null)} />
    </div>
  );
}
