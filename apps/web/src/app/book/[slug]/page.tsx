"use client";

import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";

import { BookingFlow } from "@/components/patient/booking-flow";
import { TalkHero } from "@/components/patient/talk-hero";

export default function BookPage() {
  const { slug } = useParams<{ slug: string }>();
  const form = useSearchParams().get("form") === "1";
  if (!form) return <TalkHero slug={slug} />;
  return (
    <>
      <Link
        href={`/book/${slug}`}
        className="mb-4 inline-block text-sm text-slate underline underline-offset-4 hover:text-ink"
      >
        Talk or type with Maya instead
      </Link>
      <BookingFlow slug={slug} />
    </>
  );
}
