"use client";

import { createContext, useContext } from "react";

type PatientUi = { slug: string; timezone: string; openMaya: () => void };

export const PatientUiContext = createContext<PatientUi | null>(null);

export function usePatientUi() {
  const value = useContext(PatientUiContext);
  if (!value) throw new Error("usePatientUi must be used inside the patient shell");
  return value;
}
