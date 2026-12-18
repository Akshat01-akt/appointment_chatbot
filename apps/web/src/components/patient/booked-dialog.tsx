"use client";

import { useEffect, useRef } from "react";

import { Button, LinkButton } from "@/components/ui/button";
import { buildIcs, downloadIcs } from "@/lib/calendar";
import type { PatientAppointment } from "@/lib/patient-types";
import { formatDateTime } from "@/lib/time";

export function BookedDialog({
  slug,
  appointment,
  timeZone,
  email,
  phone,
  clinicName,
  onAnother,
}: {
  slug: string;
  appointment: PatientAppointment | null;
  timeZone: string;
  email: string;
  phone: string;
  clinicName: string;
  onAnother: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (appointment && !dialog.open) dialog.showModal();
    if (!appointment && dialog.open) dialog.close();
    // A modal dialog makes the rest of the page inert. When this page is left (Next.js can keep it
    // mounted but hidden), close it, or the next page would not respond to clicks.
    return () => {
      if (dialog.open) dialog.close();
    };
  }, [appointment]);

  return (
    <dialog ref={ref} className="sheet m-auto w-[min(26rem,calc(100vw-2rem))]" aria-labelledby="booked-title" onCancel={(e) => e.preventDefault()}>
      <div className="panel rounded-3xl! bg-surface p-7 text-center shadow-2xl">
        {appointment ? (
          <>
            <div aria-hidden className="confetti">
              {Array.from({ length: 16 }, (_, i) => (
                <i key={i} style={{ "--a": `${i * 22.5}deg`, "--d": `${70 + (i % 4) * 18}px` } as React.CSSProperties} />
              ))}
            </div>
            <svg viewBox="0 0 84 84" className="mx-auto mb-3 h-20 w-20" aria-hidden>
              <circle cx="42" cy="42" r="40" className="fill-booked-soft stroke-booked draw-circle" strokeWidth="3" fill="none" />
              <path d="M26 43l11 11 21-23" className="stroke-booked draw-tick" strokeWidth="5" strokeLinecap="round" strokeLinejoin="round" fill="none" />
            </svg>
            <h2 id="booked-title" className="font-display text-2xl font-bold">
              You&apos;re booked
            </h2>
            <p className="mt-1 text-sm text-slate">
              {email ? `We've emailed the details to ${email}.` : phone ? `The clinic will contact you on ${phone}.` : null}
            </p>
            <dl className="mt-5 rounded-2xl border border-dashed border-line p-4 text-left text-sm">
              <dt className="sr-only">Treatment</dt>
              <dd className="font-semibold">{appointment.service_name}</dd>
              <dt className="sr-only">Doctor</dt>
              <dd>{appointment.doctor_name}</dd>
              <dt className="sr-only">When</dt>
              <dd className="text-slate">{formatDateTime(appointment.start_at, timeZone)}</dd>
            </dl>
            <div className="mt-5 flex flex-col gap-2">
              <LinkButton href={`/book/${slug}/appointments`} onClick={() => ref.current?.close()}>
                See my appointments
              </LinkButton>
              <Button
                type="button"
                variant="secondary"
                onClick={() =>
                  downloadIcs(
                    "appointment.ics",
                    buildIcs({
                      id: appointment.id,
                      title: `${appointment.service_name} with ${appointment.doctor_name}`,
                      start: appointment.start_at,
                      end: appointment.end_at,
                      location: clinicName,
                      description: `Booked at ${clinicName}.`,
                    }),
                  )
                }
              >
                Add to calendar
              </Button>
              <Button variant="secondary" type="button" onClick={onAnother}>
                Book another visit
              </Button>
            </div>
          </>
        ) : null}
      </div>
    </dialog>
  );
}
