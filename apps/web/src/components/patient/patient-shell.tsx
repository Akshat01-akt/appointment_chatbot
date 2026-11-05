"use client";

import { motion } from "motion/react";
import Link from "next/link";
import { useParams, usePathname, useSearchParams } from "next/navigation";
import { useEffect, useId, useMemo, useState } from "react";

import { Backdrop } from "@/components/ui/backdrop";
import { ThemeToggle } from "@/components/theme-toggle";
import { ApiError } from "@/lib/api";
import { useCatalog, useMe } from "@/lib/patient-api";

import { MayaPanel } from "./maya-panel";
import { NotifyButton } from "./notify-button";
import { PatientUiContext } from "./patient-context";

export function PatientShell({ children }: { children: React.ReactNode }) {
  const { slug } = useParams<{ slug: string }>();
  const pathname = usePathname();
  const catalog = useCatalog(slug);
  const signedIn = useMe(slug).data;
  const form = useSearchParams().get("form") === "1";
  const pill = useId();
  const [mayaOpen, setMayaOpen] = useState(false);
  // The booking page opens on Maya built in; the side panel stays on the form flow and the other pages.
  const onHome = pathname === `/book/${slug}` && !form;
  useEffect(() => {
    // eslint-disable-next-line react-hooks/set-state-in-effect
    if (onHome) setMayaOpen(false); // so a hidden panel does not reopen on the next page
  }, [onHome]);
  const ui = useMemo(
    () => ({ slug, timezone: catalog.data?.clinic.timezone ?? "Asia/Kolkata", openMaya: () => setMayaOpen(true) }),
    [slug, catalog.data?.clinic.timezone],
  );

  if (catalog.error) {
    const missing = catalog.error instanceof ApiError && catalog.error.status === 404;
    return (
      <main className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4 text-center">
        <Backdrop />
        <h1 className="font-display text-2xl font-bold">
          {missing ? "This booking page isn't available" : "We couldn't load this page"}
        </h1>
        <p className="mt-2 text-slate">
          {missing
            ? "Check the link you were given, or contact the clinic directly."
            : "Check your connection and refresh the page."}
        </p>
      </main>
    );
  }

  const base = `/book/${slug}`;
  const tabs = [
    { href: base, label: "Book a visit" },
    { href: `${base}/appointments`, label: "My appointments" },
    { href: `${base}/contact`, label: "Contact" },
  ];

  return (
    <PatientUiContext.Provider value={ui}>
      <Backdrop className="backdrop-live" />
      <header className="sticky top-0 z-30 border-b border-line bg-bg/80 backdrop-blur-md">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-4 gap-y-2 px-4 py-3 sm:px-6">
          <Link href={base} className="order-1 flex items-center gap-2 font-display text-lg font-bold">
            <span aria-hidden className="grid h-8 w-8 place-items-center rounded-lg bg-booked text-on-booked">
              <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                <path d="M7 3c-2.5 0-4 2-4 4.5 0 2 1 3 1.5 5 .6 2.3.7 8.5 2.5 8.5 1.6 0 1.5-5 3-5s1.4 5 3 5c1.8 0 1.9-6.2 2.5-8.5.5-2 1.5-3 1.5-5C17 5 15.5 3 13 3c-1.5 0-1.7.8-3 .8S8.5 3 7 3z" />
              </svg>
            </span>
            {catalog.data?.clinic.name ?? " "}
          </Link>
          <div className="order-2 flex items-center gap-2 sm:order-3">
            {signedIn ? <NotifyButton slug={slug} /> : null}
            <ThemeToggle />
          </div>
          <nav aria-label="Booking" className="order-3 -mx-1 flex w-full gap-1 overflow-x-auto px-1 sm:order-2 sm:mx-0 sm:w-auto sm:overflow-visible sm:px-0">
            {tabs.map((t) => {
              const active = pathname === t.href;
              return (
                <Link
                  key={t.href}
                  href={t.href}
                  aria-current={active ? "page" : undefined}
                  className={`relative isolate whitespace-nowrap rounded-full px-3 py-1.5 text-sm font-medium transition-colors ${
                    active ? "text-ink" : "text-slate hover:-translate-y-0.5 hover:bg-booked-soft/60 hover:text-ink"
                  }`}
                >
                  {active ? (
                    <motion.span
                      layoutId={pill}
                      aria-hidden
                      className="absolute inset-0 -z-10 rounded-full bg-booked-soft shadow-sm ring-1 ring-booked/30"
                      transition={{ type: "spring", stiffness: 400, damping: 30 }}
                    />
                  ) : null}
                  {t.label}
                </Link>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto w-full max-w-5xl flex-1 px-4 pb-28 pt-6 sm:px-6">{children}</main>

      {onHome ? null : (
      <>
      <button
        type="button"
        onClick={() => setMayaOpen((o) => !o)}
        aria-expanded={mayaOpen}
        className="btn fab fixed bottom-5 right-5 z-40 inline-flex items-center gap-2 rounded-full bg-btn px-5 py-3 text-sm font-semibold text-on-btn shadow-lg hover:bg-btn-hover pop"
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M21 12a8 8 0 01-11.6 7.1L4 20l1-4.6A8 8 0 1121 12z" />
        </svg>
        Ask Maya
      </button>
      <MayaPanel slug={slug} open={mayaOpen} onClose={() => setMayaOpen(false)} />
      </>
      )}
    </PatientUiContext.Provider>
  );
}
