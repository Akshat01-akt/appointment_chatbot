"use client";

import { useQualifications, useSpecialties } from "@/lib/queries";

/** A specialty select and a qualification checklist (shared entries plus the clinic's own). */
export function SpecialtyFields({
  idPrefix,
  specialtyId,
  qualificationIds,
  disabled,
  onSpecialty,
  onQualifications,
}: {
  idPrefix: string;
  specialtyId: string | null;
  qualificationIds: string[];
  disabled?: boolean;
  onSpecialty: (id: string | null) => void;
  onQualifications: (ids: string[]) => void;
}) {
  const specialties = useSpecialties();
  const qualifications = useQualifications();
  const specialtyList = (specialties.data ?? []).filter((s) => s.is_active || s.id === specialtyId);

  return (
    <div className="grid gap-4">
      <div className="flex max-w-sm flex-col gap-1.5">
        <label htmlFor={`${idPrefix}-specialty`} className="text-sm font-medium">Specialty</label>
        <select
          id={`${idPrefix}-specialty`}
          className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm disabled:opacity-60"
          value={specialtyId ?? ""}
          disabled={disabled || specialties.isPending}
          onChange={(e) => onSpecialty(e.target.value || null)}
        >
          <option value="">No specialty</option>
          {specialtyList.map((s) => (
            <option key={s.id} value={s.id}>{s.name}</option>
          ))}
        </select>
      </div>
      <fieldset>
        <legend className="mb-1.5 text-sm font-medium">Qualifications</legend>
        <div role="group" aria-label="Qualifications" className="flex flex-wrap gap-x-4 gap-y-2">
          {qualifications.isPending ? <p className="text-sm text-slate">Loading…</p> : null}
          {(qualifications.data ?? []).map((q) => (
            <label key={q.id} className="flex items-center gap-2 text-sm">
              <input
                type="checkbox"
                checked={qualificationIds.includes(q.id)}
                disabled={disabled}
                onChange={(e) =>
                  onQualifications(e.target.checked ? [...qualificationIds, q.id] : qualificationIds.filter((x) => x !== q.id))
                }
              />
              {q.name}
            </label>
          ))}
        </div>
      </fieldset>
    </div>
  );
}
