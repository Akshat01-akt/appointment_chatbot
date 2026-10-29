"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError } from "@/lib/api";
import { patientApi, useContact } from "@/lib/patient-api";
import { WEEKDAYS } from "@/lib/patient-time";
import type { CallbackBody } from "@/lib/patient-types";

import { usePatientUi } from "./patient-context";

function clock(value: string) {
  const [h, m] = value.split(":").map(Number);
  return `${h % 12 || 12}:${String(m).padStart(2, "0")} ${h >= 12 ? "PM" : "AM"}`;
}

function CallbackForm({ slug }: { slug: string }) {
  const [form, setForm] = useState({ name: "", phone: "", email: "", message: "", preferred_time: "", consent: false });
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [touched, setTouched] = useState(false);
  const set = (patch: Partial<typeof form>) => setForm((f) => ({ ...f, ...patch }));

  const missing = {
    name: !form.name.trim() ? "Enter your name." : undefined,
    phone: form.phone.trim().length < 5 ? "Enter a phone number we can call." : undefined,
    consent: !form.consent ? "Tick the box so we know we may call you." : undefined,
  };

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setTouched(true);
    if (missing.name || missing.phone || missing.consent) return;
    setBusy(true);
    setError(null);
    const body: CallbackBody = {
      name: form.name.trim(),
      phone: form.phone.trim(),
      consent: true,
      ...(form.email.trim() ? { email: form.email.trim() } : {}),
      ...(form.message.trim() ? { message: form.message.trim() } : {}),
      ...(form.preferred_time.trim() ? { preferred_time: form.preferred_time.trim() } : {}),
    };
    try {
      const { reference } = await patientApi(slug).callback(body);
      setSent(reference);
    } catch (err) {
      setError(
        err instanceof ApiError && err.status === 429
          ? "You've sent several requests already. The clinic has them and will call you."
          : err instanceof ApiError && err.status === 422
            ? "Check the details and try again. If you added an email, make sure it's valid."
            : "We couldn't send your request. Check your connection and try again.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (sent) {
    return (
      <div role="status" className="swap-in rounded-2xl border border-booked bg-booked-soft p-6">
        <h3 className="font-display text-xl font-bold">We&apos;ve got your request</h3>
        <p className="mt-1 text-sm">
          The clinic team has been alerted and will call you back. Your reference is <strong>{sent}</strong>.
        </p>
      </div>
    );
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4 rounded-2xl border border-line bg-surface p-5">
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="cb-name" label="Your name" autoComplete="name" value={form.name} error={touched ? missing.name : undefined} onChange={(e) => set({ name: e.target.value })} />
        <Field id="cb-phone" label="Phone number" type="tel" autoComplete="tel" value={form.phone} error={touched ? missing.phone : undefined} onChange={(e) => set({ phone: e.target.value })} />
        <Field id="cb-email" label="Email (optional)" type="email" autoComplete="email" value={form.email} onChange={(e) => set({ email: e.target.value })} />
        <Field id="cb-time" label="Best time to call (optional)" value={form.preferred_time} placeholder="e.g. after 5 pm" maxLength={100} onChange={(e) => set({ preferred_time: e.target.value })} />
      </div>
      <div className="flex flex-col gap-1.5">
        <label htmlFor="cb-message" className="text-sm font-medium">
          What would you like to talk about? (optional)
        </label>
        <textarea
          id="cb-message"
          rows={3}
          maxLength={1000}
          value={form.message}
          onChange={(e) => set({ message: e.target.value })}
          className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm"
        />
      </div>
      <div>
        <label className="flex items-start gap-3 text-sm text-slate">
          <input
            type="checkbox"
            checked={form.consent}
            onChange={(e) => set({ consent: e.target.checked })}
            className="mt-0.5 h-4 w-4 accent-[var(--booked)]"
          />
          <span>You may call or email me about this request.</span>
        </label>
        {touched && missing.consent ? <p className="mt-1 text-sm text-danger">{missing.consent}</p> : null}
      </div>
      {error ? (
        <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
          {error}
        </p>
      ) : null}
      <Button type="submit" disabled={busy}>
        {busy ? "Sending…" : "Request a call back"}
      </Button>
    </form>
  );
}

export function ContactView({ slug }: { slug: string }) {
  const { openMaya } = usePatientUi();
  const contact = useContact(slug);

  return (
    <div>
      <h1 className="font-display text-3xl font-bold tracking-tight sm:text-4xl">Talk to the clinic</h1>
      <p className="mt-2 max-w-xl text-slate">
        Prefer a person? Call us, ask for a call back, or chat with Maya and ask for the team.
      </p>

      <div className="mt-8 grid gap-8 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <div className="space-y-8">
          <section aria-labelledby="cb-title">
            <h2 id="cb-title" className="mb-3 font-display text-xl font-bold">
              Request a call back
            </h2>
            <CallbackForm slug={slug} />
          </section>
          <section className="rounded-2xl border border-line bg-surface p-5">
            <h2 className="font-display text-xl font-bold">Chat with Maya</h2>
            <p className="mt-1 text-sm text-slate">
              Ask a question or book in the chat. If you want a person, say so and Maya will hand your chat to the team, who
              reply in the same window.
            </p>
            <Button type="button" variant="secondary" className="mt-3" onClick={openMaya}>
              Open the chat
            </Button>
          </section>
        </div>

        <aside className="space-y-4">
          {contact.isPending ? <p role="status" className="text-slate">Loading…</p> : null}
          {contact.isError ? (
            <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
              We couldn&apos;t load the clinic details. The call-back form still works.
            </p>
          ) : null}
          {contact.data ? (
            <>
              <div className="rounded-2xl border border-line bg-surface p-5 text-sm">
                <h2 className="font-display text-lg font-bold">{contact.data.name}</h2>
                <ul className="mt-3 space-y-2">
                  {contact.data.phone ? (
                    <li>
                      <span className="text-slate">Phone </span>
                      <a className="font-semibold text-booked underline" href={`tel:${contact.data.phone.replace(/\s/g, "")}`}>
                        {contact.data.phone}
                      </a>
                    </li>
                  ) : null}
                  {contact.data.email ? (
                    <li>
                      <span className="text-slate">Email </span>
                      <a className="font-semibold text-booked underline" href={`mailto:${contact.data.email}`}>
                        {contact.data.email}
                      </a>
                    </li>
                  ) : null}
                  {contact.data.address ? (
                    <li>
                      <span className="text-slate">Address </span>
                      {contact.data.address}
                    </li>
                  ) : null}
                  {!contact.data.phone && !contact.data.email && !contact.data.address ? (
                    <li className="text-slate">The clinic hasn&apos;t added contact details yet. Use the call-back form.</li>
                  ) : null}
                </ul>
              </div>
              <div className="rounded-2xl border border-line bg-surface p-5 text-sm">
                <h2 className="font-display text-lg font-bold">When a doctor is in</h2>
                <dl className="mt-3 space-y-1.5">
                  {contact.data.hours.map((h) => (
                    <div key={h.weekday} className="flex justify-between gap-3">
                      <dt className="text-slate">{WEEKDAYS[h.weekday]}</dt>
                      <dd className="text-right">
                        {h.spans.length ? h.spans.map((s) => `${clock(s.start)} – ${clock(s.end)}`).join(", ") : "Closed"}
                      </dd>
                    </div>
                  ))}
                </dl>
              </div>
            </>
          ) : null}
        </aside>
      </div>
    </div>
  );
}
