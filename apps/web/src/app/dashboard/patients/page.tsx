"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { PageHeader } from "@/components/dashboard/page-header";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api";

type Patient = { id: string; name: string; email: string | null; phone: string | null };

export default function PatientsPage() {
  const [term, setTerm] = useState("");
  const patients = useQuery({ queryKey: ["customers"], queryFn: () => api<Patient[]>("/customers"), retry: false });
  const needle = term.trim().toLowerCase();
  const shown = (patients.data ?? []).filter((p) =>
    [p.name, p.email ?? "", p.phone ?? ""].some((v) => v.toLowerCase().includes(needle)),
  );

  return (
    <>
      <PageHeader title="Patients" description="Everyone who has booked or chatted with your clinic." />
      {patients.isPending ? (
        <Loading className="text-slate">Loading…</Loading>
      ) : patients.isError ? (
        <p role="alert" className="panel p-4 text-sm text-slate">Your role cannot see the patient list.</p>
      ) : (
        <>
          <label htmlFor="patient-search" className="sr-only">Search patients</label>
          <input
            id="patient-search"
            type="search"
            value={term}
            onChange={(e) => setTerm(e.target.value)}
            placeholder="Search by name, email or phone"
            className="mb-4 w-full max-w-md rounded-md border border-line bg-surface px-3 py-2.5 text-sm"
          />
          {shown.length === 0 ? (
            <p className="panel p-4 text-sm text-slate">{patients.data.length === 0 ? "No patients yet. They appear here after their first booking." : "No one matches that search."}</p>
          ) : (
            <ul className="grid gap-2">
              {shown.map((p) => (
                <li key={p.id} className="panel flex flex-wrap items-baseline justify-between gap-x-6 gap-y-1 p-3">
                  <span className="font-semibold">{p.name}</span>
                  <span className="text-sm text-slate">{[p.email, p.phone].filter(Boolean).join(" · ") || "No contact details"}</span>
                </li>
              ))}
            </ul>
          )}
        </>
      )}
    </>
  );
}
