"use client";

import { useParams, useSearchParams } from "next/navigation";

import { BookingFlow } from "@/components/patient/booking-flow";
import { TalkHero } from "@/components/patient/talk-hero";
import { LinkButton } from "@/components/ui/button";

export default function BookPage() {
  const { slug } = useParams<{ slug: string }>();
  const form = useSearchParams().get("form") === "1";
  if (!form) return <TalkHero slug={slug} />;
  return (
    <>
      <LinkButton href={`/book/${slug}`} variant="secondary" size="sm" className="mb-4">
        Talk or type with Maya instead
      </LinkButton>
      <BookingFlow slug={slug} />
    </>
  );
}
