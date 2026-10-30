"use client";

import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useOrganization, useReceptionist } from "@/lib/queries";

/** One-click access to the public booking link, on the Overview. */
export function BookingLinkBar() {
  const org = useOrganization();
  const receptionist = useReceptionist();
  const [copied, setCopied] = useState(false);
  if (!org.data) return null;

  const link = `${window.location.origin}/book/${org.data.slug}`;
  const live = receptionist.data?.status === "published";
  const whatsapp = `https://wa.me/?text=${encodeURIComponent(`Book an appointment at ${org.data.name}: ${link}`)}`;

  async function copy() {
    await navigator.clipboard.writeText(link);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <section aria-labelledby="link-bar" className="mb-6 flex flex-wrap items-center gap-3 rounded-lg border border-line bg-surface p-4">
      <div className="min-w-0 flex-1">
        <h2 id="link-bar" className="font-semibold">Your booking link</h2>
        <p className="break-all text-sm text-slate"><code>{link}</code></p>
        {receptionist.data && !live ? (
          <p className="mt-1 text-sm text-hold">Not live yet. Patients see &ldquo;not found&rdquo; until you publish the receptionist.</p>
        ) : null}
      </div>
      <div className="flex flex-wrap gap-2">
        <Button onClick={copy}>{copied ? "Copied" : "Copy link"}</Button>
        <a href={link} target="_blank" rel="noreferrer" className="btn inline-flex items-center rounded-md border border-line bg-surface/80 px-4 py-2.5 text-sm font-semibold hover:bg-surface">
          Open page
        </a>
        <a href={whatsapp} target="_blank" rel="noreferrer" className="btn inline-flex items-center rounded-md border border-line bg-surface/80 px-4 py-2.5 text-sm font-semibold hover:bg-surface">
          Share on WhatsApp
        </a>
      </div>
    </section>
  );
}
