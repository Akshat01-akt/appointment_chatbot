"use client";

import { useQueryClient } from "@tanstack/react-query";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { patientApi, patientKeys } from "@/lib/patient-api";
import type { PatientMe } from "@/lib/patient-types";

import { CodeSignIn } from "./code-sign-in";

export type Details = { name: string | null; email: string; phone: string; consent: boolean };

export function DetailsStep({
  slug,
  me,
  details,
  onChange,
}: {
  slug: string;
  me: PatientMe | null | undefined;
  details: Details;
  onChange: (next: Partial<Details>) => void;
}) {
  const queryClient = useQueryClient();
  return (
    <div className="space-y-4">
      {me ? (
        <p className="swap-in flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl bg-booked-soft px-4 py-3 text-sm">
          <span>
            Signed in as <strong>{me.email}</strong>. Your confirmation will be sent there.
          </span>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            onClick={async () => {
              await patientApi(slug).logout();
              await queryClient.invalidateQueries({ queryKey: patientKeys.me(slug) });
            }}
          >
            Not you? Sign out
          </Button>
        </p>
      ) : (
        <CodeSignIn slug={slug} email={details.email} onEmailChange={(email) => onChange({ email })} />
      )}
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          id="patient-name"
          label="Full name"
          autoComplete="name"
          value={details.name ?? me?.name ?? ""}
          onChange={(e) => onChange({ name: e.target.value })}
          placeholder="e.g. Rohan Gupta"
        />
        <Field
          id="patient-phone"
          label="Phone (optional)"
          type="tel"
          autoComplete="tel"
          value={details.phone}
          onChange={(e) => onChange({ phone: e.target.value })}
          placeholder="So the clinic can reach you"
        />
      </div>
      <label className="flex items-start gap-3 text-sm text-slate">
        <input
          type="checkbox"
          checked={details.consent}
          onChange={(e) => onChange({ consent: e.target.checked })}
          className="mt-0.5 h-4 w-4 accent-[var(--booked)]"
        />
        <span>You may contact me about this booking.</span>
      </label>
    </div>
  );
}
