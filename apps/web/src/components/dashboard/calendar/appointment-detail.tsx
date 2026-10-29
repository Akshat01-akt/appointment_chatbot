"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { SlotPicker } from "@/components/dashboard/calendar/slot-picker";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { formatDateTime } from "@/lib/time";
import type { Appointment, Slot, StaffMember } from "@/lib/types";

export function AppointmentDetail({
  appointment,
  staff,
  timeZone,
  canEdit,
  onClose,
}: {
  appointment: Appointment;
  staff: StaffMember[];
  timeZone: string;
  canEdit: boolean;
  onClose: () => void;
}) {
  const queryClient = useQueryClient();
  const [moving, setMoving] = useState(false);
  const [date, setDate] = useState("");
  const [slot, setSlot] = useState<Slot | null>(null);
  const [error, setError] = useState<string | null>(null);

  const done = () => {
    queryClient.invalidateQueries({ queryKey: ["appointments"] });
    queryClient.invalidateQueries({ queryKey: ["slots"] });
    onClose();
  };
  const fail = (e: unknown) => {
    queryClient.invalidateQueries({ queryKey: ["slots"] });
    if (e instanceof ApiError && e.code === "slot_unavailable") setSlot(null);
    setError(e instanceof ApiError ? e.message : "Something went wrong.");
  };
  const cancel = useMutation({
    mutationFn: () => api(`/appointments/${appointment.id}/cancel`, { body: {} }),
    onSuccess: done,
    onError: fail,
  });
  const move = useMutation({
    mutationFn: () => api(`/appointments/${appointment.id}/reschedule`, { body: { start_at: slot?.start_at } }),
    onSuccess: done,
    onError: fail,
  });

  return (
    <section aria-label="Appointment details" className="pop grid gap-3 rounded-lg border border-line bg-surface p-4">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h2 className="font-display text-lg font-bold">{appointment.customer_name}</h2>
          <p className="text-sm text-slate">
            {appointment.service_name} with {appointment.staff_name}
          </p>
          <p className="text-sm">{formatDateTime(appointment.start_at, timeZone)}</p>
          {appointment.customer_email ? <p className="text-sm text-slate">{appointment.customer_email}</p> : null}
          {appointment.notes ? <p className="mt-1 text-sm">{appointment.notes}</p> : null}
        </div>
        <button type="button" className="text-sm underline" onClick={onClose}>Close</button>
      </div>
      {error ? <FormMessage>{error}</FormMessage> : null}
      {canEdit && appointment.status === "confirmed" ? (
        moving ? (
          <div className="grid gap-3">
            <Field id="move-date" label="New date" type="date" value={date} onChange={(e) => { setDate(e.target.value); setSlot(null); }} />
            <SlotPicker serviceId={appointment.service_id} date={date || undefined} staff={staff} timeZone={timeZone} selected={slot} onSelect={setSlot} />
            <div className="flex gap-3">
              <Button onClick={() => { setError(null); move.mutate(); }} disabled={!slot || move.isPending}>{move.isPending ? "Moving…" : "Move appointment"}</Button>
              <Button variant="secondary" onClick={() => setMoving(false)}>Back</Button>
            </div>
          </div>
        ) : (
          <div className="flex gap-3">
            <Button variant="secondary" onClick={() => setMoving(true)}>Reschedule</Button>
            <Button variant="secondary" onClick={() => { setError(null); cancel.mutate(); }} disabled={cancel.isPending}>
              {cancel.isPending ? "Cancelling…" : "Cancel appointment"}
            </Button>
          </div>
        )
      ) : null}
    </section>
  );
}
