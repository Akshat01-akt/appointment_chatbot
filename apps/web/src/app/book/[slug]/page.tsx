"use client";

import { useParams } from "next/navigation";

import { BookingFlow } from "@/components/patient/booking-flow";

export default function BookPage() {
  const { slug } = useParams<{ slug: string }>();
  return <BookingFlow slug={slug} />;
}
