"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { SlotPicker } from "@/components/dashboard/calendar/slot-picker";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import type { Appointment, Service, Slot, StaffMember } from "@/lib/types";

export function BookingForm({
  services,
  staff,
  timeZone,
  onDone,
}: {
  services: Service[];
  staff: StaffMember[];
  timeZone: string;
  onDone: () => void;
}) {
  const bookable = services.filter((s) => s.is_active);
  const queryClient = useQueryClient();
  const [serviceId, setServiceId] = useState(bookable[0]?.id ?? "");
  const [date, setDate] = useState("");
  const [staffId, setStaffId] = useState("");
  const [slot, setSlot] = useState<Slot | null>(null);
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [consent, setConsent] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // One key per attempt: a double click or retry cannot create two bookings.
  const idempotencyKey = useRef(crypto.randomUUID());

  const eligible = staff.filter((m) => m.is_active && m.service_ids.includes(serviceId));

  const book = useMutation({
    mutationFn: () =>
      api<Appointment>("/appointments", {
        body: {
          service_id: serviceId,
          staff_id: staffId || undefined,
          start_at: slot?.start_at,
          customer: { name, email: email || undefined, phone: phone || undefined, consent },
        },
        headers: { "Idempotency-Key": idempotencyKey.current },
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["appointments"] });
      queryClient.invalidateQueries({ queryKey: ["slots"] });
      onDone();
    },
    onError: (e) => {
      queryClient.invalidateQueries({ queryKey: ["slots"] });
      if (e instanceof ApiError && e.code === "slot_unavailable") {
        setSlot(null);
        idempotencyKey.current = crypto.randomUUID();
      }
      setError(e instanceof ApiError ? (e.details?.map((d) => `${d.field}: ${d.message}`).join(" ") ?? e.message) : "Could not book.");
    },
  });

  function submit() {
    setError(null);
    if (!slot) return setError("Choose an open time.");
    if (!name.trim()) return setError("Enter the customer's name.");
    book.mutate();
  }

  if (bookable.length === 0) {
    return <p className="rounded-lg border border-dashed border-line p-4 text-slate">Add a service and a staff member with working hours before booking appointments.</p>;
  }

  return (
    <div className="grid gap-4 rounded-lg border border-line bg-surface p-4">
      <h2 className="font-display text-lg font-bold">New appointment</h2>
      {error ? <FormMessage>{error}</FormMessage> : null}
      <div className="grid gap-4 sm:grid-cols-3">
        <div className="flex flex-col gap-1.5">
          <label htmlFor="book-service" className="text-sm font-medium">Service</label>
          <select id="book-service" value={serviceId} onChange={(e) => { setServiceId(e.target.value); setStaffId(""); setSlot(null); }} className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm">
            {bookable.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </div>
        <Field id="book-date" label="Date" type="date" value={date} onChange={(e) => { setDate(e.target.value); setSlot(null); }} />
        <div className="flex flex-col gap-1.5">
          <label htmlFor="book-staff" className="text-sm font-medium">With</label>
          <select id="book-staff" value={staffId} onChange={(e) => { setStaffId(e.target.value); setSlot(null); }} className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm">
            <option value="">Anyone available</option>
            {eligible.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
          </select>
        </div>
      </div>
      <SlotPicker serviceId={serviceId} date={date || undefined} staffId={staffId} staff={staff} timeZone={timeZone} selected={slot} onSelect={setSlot} />
      <div className="grid gap-4 sm:grid-cols-3">
        <Field id="book-name" label="Customer name" value={name} onChange={(e) => setName(e.target.value)} />
        <Field id="book-email" label="Email (optional)" type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
        <Field id="book-phone" label="Phone (optional)" value={phone} onChange={(e) => setPhone(e.target.value)} />
      </div>
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} />
        The customer agrees to be contacted about this appointment
      </label>
      <div className="flex gap-3">
        <Button onClick={submit} disabled={book.isPending}>{book.isPending ? "Booking…" : "Book appointment"}</Button>
        <Button variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
    </div>
  );
}
