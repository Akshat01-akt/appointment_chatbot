"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useMemo, useState } from "react";

import { ApiError } from "@/lib/api";
import { patientApi, patientKeys, useAvailability, useCatalog, useMe } from "@/lib/patient-api";
import { nextDays, WEEKDAYS } from "@/lib/patient-time";
import type { BookingBody, PatientAppointment } from "@/lib/patient-types";
import { formatDateTime, formatPrice } from "@/lib/time";

import { BookedDialog } from "./booked-dialog";
import { DayStrip } from "./day-strip";
import { DetailsStep, type Details } from "./details-step";
import { Step } from "./step";
import { TimeGrid } from "./time-grid";
import { VisitSummary } from "./visit-summary";

const blank: Details = { name: null, email: "", phone: "", consent: false };

export function BookingFlow({ slug }: { slug: string }) {
  const queryClient = useQueryClient();
  const catalog = useCatalog(slug);
  const me = useMe(slug);

  const [step, setStep] = useState(0);
  const [serviceId, setServiceId] = useState<string>();
  const [doctorId, setDoctorId] = useState("any");
  const [day, setDay] = useState<string>();
  const [start, setStart] = useState<string>();
  const [details, setDetails] = useState<Details>(blank);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<React.ReactNode>(null);
  const [booked, setBooked] = useState<PatientAppointment | null>(null);

  const timeZone = catalog.data?.clinic.timezone ?? "Asia/Kolkata";
  const days = useMemo(() => nextDays(timeZone), [timeZone]);
  const service = catalog.data?.services.find((s) => s.id === serviceId);
  const eligible = useMemo(
    () => catalog.data?.doctors.filter((d) => serviceId && d.service_ids.includes(serviceId)) ?? [],
    [catalog.data, serviceId],
  );
  const pool = doctorId === "any" ? eligible : eligible.filter((d) => d.id === doctorId);
  const isOpen = (weekday: number) => pool.some((d) => d.working_weekdays.includes(weekday));
  const slots = useAvailability(slug, serviceId, day, doctorId === "any" ? undefined : doctorId);

  if (catalog.isPending) return <p role="status" className="py-10 text-center text-slate">Loading…</p>;
  if (!catalog.data) return null;

  const firstOpenDay = (doctors: typeof eligible) =>
    days.find((d) => doctors.some((doc) => doc.working_weekdays.includes(d.weekday)))?.ymd;

  function pickService(id: string) {
    setServiceId(id);
    setDoctorId("any");
    setDay(undefined);
    setStart(undefined);
    setError(null);
    setStep(1);
  }

  function pickDoctor(id: string) {
    const doctors = id === "any" ? eligible : eligible.filter((d) => d.id === id);
    setDoctorId(id);
    setDay(firstOpenDay(doctors)); // show times straight away
    setStart(undefined);
    setError(null);
    setStep(2);
  }

  const doctorLabel =
    doctorId === "any"
      ? "Any available doctor"
      : (eligible.find((d) => d.id === doctorId)?.name ?? "");
  const whenLabel = start ? formatDateTime(start, timeZone) : undefined;
  const signedIn = Boolean(me.data);
  const name = (details.name ?? me.data?.name ?? "").trim();
  const email = details.email.trim();
  const reachable = signedIn || email.includes("@") || Boolean(details.phone.trim());
  const ready = Boolean(start && name && details.consent && service && reachable);

  async function confirm() {
    if (!service || !start) return;
    setBusy(true);
    setError(null);
    const body: BookingBody = {
      service_id: service.id,
      start_at: start,
      name,
      consent: true,
      ...(doctorId !== "any" ? { staff_id: doctorId } : {}),
      ...(details.phone.trim() ? { phone: details.phone.trim() } : {}),
      ...(!signedIn && email ? { email } : {}),
    };
    try {
      const appointment = signedIn ? await patientApi(slug).book(body) : await patientApi(slug).guestBook(body);
      setBooked(appointment);
      await queryClient.invalidateQueries({ queryKey: patientKeys.appointments(slug) });
      await queryClient.invalidateQueries({ queryKey: patientKeys.me(slug) }); // now has a name
      await queryClient.invalidateQueries({ queryKey: ["patient", slug, "availability"] });
    } catch (e) {
      if (e instanceof ApiError && e.code === "slot_unavailable") {
        setError("That time was just taken. Pick another time.");
        setStart(undefined);
        setStep(2);
        await queryClient.invalidateQueries({ queryKey: ["patient", slug, "availability"] });
      } else if (e instanceof ApiError && e.code === "one_per_day") {
        setError(
          <>
            You already have a visit that day. Pick another day, or{" "}
            <Link href={`/book/${slug}/appointments`} className="font-semibold underline">
              change it under My appointments
            </Link>
            .
          </>,
        );
      } else if (e instanceof ApiError && e.status === 401) {
        setError("Your sign-in expired. Sign in again to confirm.");
        await queryClient.invalidateQueries({ queryKey: patientKeys.me(slug) });
      } else if (e instanceof ApiError && e.status === 429) {
        setError("Too many attempts. Wait a minute and try again.");
      } else if (e instanceof ApiError && e.status === 422) {
        setError("Check your name, an email or phone number, and that you agreed to be contacted, then try again.");
      } else {
        setError("We couldn't book that. Check your connection and try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  function startOver() {
    setBooked(null);
    setStep(0);
    setServiceId(undefined);
    setDoctorId("any");
    setDay(undefined);
    setStart(undefined); // the person's own details stay for the next visit
  }

  const state = (i: number) => (step === i ? "active" : step > i ? "done" : "locked");

  return (
    <div>
      <div className="mb-6">
        <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">Book your visit in about a minute</h1>
        <p className="mt-2 max-w-xl text-slate">
          Choose a treatment, pick a doctor and a time that suits you. You&apos;ll get a confirmation by email.
        </p>
      </div>

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_20rem]">
        <div>
          <Step index={0} title="What do you need?" value={service?.name} state={state(0)} onEdit={() => setStep(0)}>
            <div className="grid gap-3 sm:grid-cols-2">
              {catalog.data.services.map((s) => (
                <button
                  key={s.id}
                  type="button"
                  aria-pressed={serviceId === s.id}
                  onClick={() => pickService(s.id)}
                  className={`choice glow relative rounded-xl border p-4 pr-10 text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-booked hover:shadow-md active:scale-[0.98] ${
                    serviceId === s.id ? "border-booked bg-booked-soft" : "border-line bg-surface"
                  }`}
                >
                  <span className="block font-semibold">{s.name}</span>
                  {s.description ? <span className="mt-0.5 block text-sm text-slate">{s.description}</span> : null}
                  <span className="mt-2 flex justify-between text-sm text-slate">
                    <span>{s.duration_minutes} min</span>
                    <span>{formatPrice(s.price_minor, s.currency)}</span>
                  </span>
                </button>
              ))}
            </div>
          </Step>

          <Step index={1} title="Who would you like to see?" value={doctorLabel} state={state(1)} onEdit={() => setStep(1)}>
            <div className="grid gap-3 sm:grid-cols-2">
              <button
                type="button"
                aria-pressed={doctorId === "any"}
                onClick={() => pickDoctor("any")}
                className={`choice glow relative rounded-xl border p-4 pr-10 text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-booked hover:shadow-md active:scale-[0.98] ${
                  doctorId === "any" ? "border-booked bg-booked-soft" : "border-line bg-surface"
                }`}
              >
                <span className="block font-semibold">Any available doctor</span>
                <span className="text-sm text-slate">The earliest time wins</span>
              </button>
              {eligible.map((d) => (
                <button
                  key={d.id}
                  type="button"
                  aria-pressed={doctorId === d.id}
                  onClick={() => pickDoctor(d.id)}
                  className={`choice glow relative rounded-xl border p-4 pr-10 text-left transition-all duration-200 hover:-translate-y-0.5 hover:border-booked hover:shadow-md active:scale-[0.98] ${
                    doctorId === d.id ? "border-booked bg-booked-soft" : "border-line bg-surface"
                  }`}
                >
                  <span className="block font-semibold">{d.name}</span>
                  <span className="text-sm text-slate">{d.title}</span>
                  <span className="mt-2 flex gap-1" role="img" aria-label={`Works ${d.working_weekdays.map((w) => WEEKDAYS[w]).join(", ")}`}>
                    {WEEKDAYS.map((w, i) => (
                      <i
                        key={w}
                        aria-hidden
                        className={`grid h-5 w-5 place-items-center rounded text-[0.65rem] not-italic ${
                          d.working_weekdays.includes(i) ? "bg-booked text-on-booked" : "bg-line text-slate"
                        }`}
                      >
                        {w[0]}
                      </i>
                    ))}
                  </span>
                </button>
              ))}
            </div>
          </Step>

          <Step index={2} title="Pick a day and time" value={whenLabel} state={state(2)} onEdit={() => setStep(2)}>
            <DayStrip
              days={days}
              selected={day}
              isOpen={isOpen}
              onSelect={(ymd) => {
                setDay(ymd);
                setStart(undefined);
              }}
            />
            {day ? (
              <TimeGrid
                slots={slots.data}
                timeZone={timeZone}
                selected={start}
                loading={slots.isFetching && !slots.data}
                failed={slots.isError}
                onSelect={(s) => {
                  setStart(s);
                  setError(null);
                  setStep(3);
                }}
              />
            ) : (
              <p className="rounded-xl bg-bg px-4 py-6 text-center text-sm text-slate">Pick a day to see the times.</p>
            )}
          </Step>

          <Step index={3} title="Your details" value={name} state={state(3)} onEdit={() => setStep(3)}>
            <DetailsStep slug={slug} me={me.data} details={details} onChange={(next) => setDetails((d) => ({ ...d, ...next }))} />
          </Step>
        </div>

        <VisitSummary
          service={service}
          doctor={doctorLabel}
          when={whenLabel}
          ready={ready}
          busy={busy}
          error={error}
          onConfirm={confirm}
        />
      </div>

      <BookedDialog
        slug={slug}
        appointment={booked}
        timeZone={timeZone}
        email={me.data?.email ?? email}
        phone={details.phone.trim()}
        clinicName={catalog.data.clinic.name}
        onAnother={startOver}
      />
    </div>
  );
}
