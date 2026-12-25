import Link from "next/link";

export function Brand({ href = "/", shrink = false }: { href?: string; shrink?: boolean }) {
  return (
    <Link href={href} className="inline-flex items-center gap-2 font-display text-lg font-bold">
      <span aria-hidden className="grid h-7 w-7 place-items-center rounded-md bg-btn text-on-btn">
        <svg viewBox="0 0 16 16" className="h-4 w-4" fill="none" stroke="currentColor" strokeWidth="2">
          <path d="M3 8.5l3.2 3L13 4.5" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
      <span className={shrink ? "max-[420px]:sr-only" : undefined}>AI Receptionist</span>
    </Link>
  );
}
