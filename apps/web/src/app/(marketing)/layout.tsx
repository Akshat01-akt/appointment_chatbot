import { Backdrop } from "@/components/ui/backdrop";
import { Brand } from "@/components/ui/brand";
import { LinkButton } from "@/components/ui/button";
import Link from "next/link";
import { Splash } from "@/components/marketing/splash";
import { ThemeToggle } from "@/components/theme-toggle";

export default function MarketingLayout({ children }: LayoutProps<"/">) {
  return (
    <>
      <Splash />
      <Backdrop />
      <header className="sticky top-0 z-20 border-b border-line bg-bg/70 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-4 sm:px-6">
          <Brand shrink />
          <nav aria-label="Main" className="flex items-center gap-2 sm:gap-4">
            <ThemeToggle />
            <Link href="/login" className="whitespace-nowrap px-2 py-2 text-sm font-medium hover:underline">
              Log in
            </Link>
            <LinkButton href="/register" className="whitespace-nowrap">Get started</LinkButton>
          </nav>
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-line">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-6 text-sm text-slate sm:px-6">
          <Brand />
          
        </div>
      </footer>
    </>
  );
}
