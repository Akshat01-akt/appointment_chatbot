"use client";

import { useParams } from "next/navigation";

import { ContactView } from "@/components/patient/contact-view";

export default function ContactPage() {
  const { slug } = useParams<{ slug: string }>();
  return <ContactView slug={slug} />;
}
