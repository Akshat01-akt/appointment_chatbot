"use client";

import { useParams } from "next/navigation";

import { AppointmentsView } from "@/components/patient/appointments-view";

export default function AppointmentsPage() {
  const { slug } = useParams<{ slug: string }>();
  return <AppointmentsView slug={slug} />;
}
