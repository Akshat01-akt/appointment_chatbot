import { Brand } from "@/components/ui/brand";
import { LinkButton } from "@/components/ui/button";
import Link from "next/link";

export default function MarketingLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <header className="border-b border-line">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Brand />
          <nav aria-label="Main" className="flex items-center gap-2 sm:gap-4">
            <Link href="/login" className="px-2 py-2 text-sm font-medium hover:underline">
              Log in
            </Link>
            <LinkButton href="/register">Start free</LinkButton>
          </nav>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-slate sm:px-6">
          <Brand />
          <p>Early development build. Features shown are being built in stages.</p>
        </div>
      </footer>
    </>
  );
}
