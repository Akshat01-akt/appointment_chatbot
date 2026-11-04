"use client";

import QRCode from "qrcode";
import { motion } from "motion/react";
import { useEffect, useState } from "react";

import { Button, LinkButton } from "@/components/ui/button";

export function BookingLink({ slug, live }: { slug: string; live: boolean }) {
  const link = `${process.env.NEXT_PUBLIC_SITE_URL?.replace(/\/$/, "") || window.location.origin}/book/${slug}`;
  const [qr, setQr] = useState<string>();
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let current = true;
    QRCode.toDataURL(link, { margin: 2, width: 320 }).then((url) => current && setQr(url));
    return () => {
      current = false;
    };
  }, [link]);

  async function copy() {
    await navigator.clipboard.writeText(link);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  return (
    <section aria-labelledby="booking-link" className="mb-6 flex flex-wrap items-center gap-6 panel p-4">
      {qr ? (
        <motion.img
          src={qr}
          alt="QR code for your booking link"
          width={112}
          height={112}
          initial={{ opacity: 0, scale: 0.8, rotate: -6 }}
          animate={{ opacity: 1, scale: 1, rotate: 0 }}
          whileHover={{ scale: 1.08, rotate: 2 }}
          transition={{ type: "spring", stiffness: 260, damping: 18 }}
          className="rounded-md border border-line bg-white shadow-md"
        />
      ) : (
        <div className="skeleton h-28 w-28 rounded-md border border-line" />
      )}
      <div className="min-w-0 flex-1">
        <h2 id="booking-link" className="font-semibold">Your booking link</h2>
        <p className="mt-1 text-sm text-slate">
          Share it on your website, WhatsApp or Google profile. The QR code is for reception or printed cards.
        </p>
        <p className="mt-2 break-all rounded-md border border-line bg-bg px-3 py-2 text-sm"><code>{link}</code></p>
        {live ? null : (
          <p className="mt-2 text-sm text-slate">Not live yet. Patients see &ldquo;not found&rdquo; until you publish the receptionist.</p>
        )}
        <div className="mt-3 flex flex-wrap gap-2">
          <Button variant="secondary" onClick={copy}>{copied ? "Copied" : "Copy link"}</Button>
          {qr ? (
            <LinkButton variant="secondary" href={qr} download={`${slug}-booking-qr.png`}>Download QR code</LinkButton>
          ) : null}
        </div>
      </div>
    </section>
  );
}
