"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useMemo, useRef, useState } from "react";

import { Button } from "@/components/ui/button";
import { ApiError } from "@/lib/api";
import { patientApi, patientKeys, useAvailability, useCatalog } from "@/lib/patient-api";
import { nextDays } from "@/lib/patient-time";
import type { PatientAppointment } from "@/lib/patient-types";
import { formatDateTime } from "@/lib/time";

import { DayStrip } from "./day-strip";
import { TimeGrid } from "./time-grid";

/** Move a visit to another time with the same doctor. */
export function RescheduleDialog({
  slug,
  appointment,
  onClose,
}: {
  slug: string;
  appointment: PatientAppointment | null;
  onClose: () => void;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const queryClient = useQueryClient();
  const catalog = useCatalog(slug);
  const [day, setDay] = useState<string>();
  const [start, setStart] = useState<string>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const dialog = ref.current;
    if (!dialog) return;
    if (appointment && !dialog.open) dialog.showModal();
    if (!appointment && dialog.open) dialog.close();
    return () => {
      if (dialog.open) dialog.close(); // never leave the page behind a modal when it is hidden
    };
  }, [appointment]);

  const timeZone = catalog.data?.clinic.timezone ?? "Asia/Kolkata";
  const days = useMemo(() => nextDays(timeZone), [timeZone]);
  const doctor = catalog.data?.doctors.find((d) => d.id === appointment?.staff_id);
  const slots = useAvailability(slug, appointment?.service_id, day, appointment?.staff_id, appointment?.id);

  function close() {
    setDay(undefined);
    setStart(undefined);
    setError(null);
    onClose();
  }

  async function move() {
    if (!appointment || !start) return;
    setBusy(true);
    setError(null);
    try {
      await patientApi(slug).reschedule(appointment.id, start, appointment.staff_id);
      await queryClient.invalidateQueries({ queryKey: patientKeys.appointments(slug) });
      await queryClient.invalidateQueries({ queryKey: ["patient", slug, "availability"] });
      close();
    } catch (e) {
      if (e instanceof ApiError && e.code === "slot_unavailable") {
        setError("That time was just taken. Pick another time.");
        setStart(undefined);
      } else if (e instanceof ApiError && [403, 409].includes(e.status)) {
        setError(e.message);
      } else {
        setError("We couldn't move your visit. Check your connection and try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <dialog ref={ref} className="sheet m-auto w-[min(34rem,calc(100vw-2rem))]" aria-labelledby="move-title" onClose={close}>
      <div className="panel max-h-[calc(100dvh-3rem)] overflow-y-auto rounded-3xl! bg-surface p-6 shadow-2xl">
        {appointment ? (
          <>
            <h2 id="move-title" className="font-display text-xl font-bold">
              Move your visit
            </h2>
            <p className="mt-1 text-sm text-slate">
              {appointment.service_name} with {appointment.doctor_name}, now {formatDateTime(appointment.start_at, timeZone)}.
            </p>
            <div className="mt-4">
              <DayStrip
                days={days}
                selected={day}
                isOpen={(w) => Boolean(doctor?.working_weekdays.includes(w))}
                onSelect={(ymd) => {
                  setDay(ymd);
                  setStart(undefined);
                  setError(null);
                }}
              />
              {day ? (
                <TimeGrid
                  slots={slots.data}
                  timeZone={timeZone}
                  selected={start}
                  loading={slots.isFetching && !slots.data}
                  failed={slots.isError}
                  onSelect={setStart}
                />
              ) : (
                <p className="rounded-xl bg-bg px-4 py-6 text-center text-sm text-slate">Pick a day to see the times.</p>
              )}
            </div>
            {error ? (
              <p role="alert" className="mt-3 rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
                {error}
              </p>
            ) : null}
            <div className="mt-5 flex justify-end gap-2">
              <Button variant="secondary" type="button" onClick={close}>
                Keep my time
              </Button>
              <Button type="button" disabled={!start || busy} onClick={move}>
                {busy ? "Moving…" : start ? `Move to ${formatDateTime(start, timeZone)}` : "Move visit"}
              </Button>
            </div>
          </>
        ) : null}
      </div>
    </dialog>
  );
}
