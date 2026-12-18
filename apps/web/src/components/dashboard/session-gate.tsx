"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { DashboardNav } from "@/components/dashboard/nav";
import { NotificationBell } from "@/components/dashboard/notification-bell";
import { Backdrop } from "@/components/ui/backdrop";
import { ThemeToggle } from "@/components/theme-toggle";
import { Brand } from "@/components/ui/brand";
import { Button, LinkButton } from "@/components/ui/button";
import { ApiError, api, setActiveOrganization } from "@/lib/api";
import { useMe } from "@/lib/queries";
import { roleLabels } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

function VerifyBanner() {
  const resend = useMutation({ mutationFn: () => api("/auth/resend-verification", { method: "POST" }) });
  return (
    <div className="bg-hold-soft px-4 py-2 text-center text-sm text-hold" role="status">
      Verify your email to invite teammates. We sent a 6-digit code to your inbox.{" "}
      <LinkButton href="/verify-email" size="sm">
        Enter code
      </LinkButton>{" "}
      {resend.isSuccess ? (
        "Sent again."
      ) : (
        <Button type="button" variant="secondary" size="sm" onClick={() => resend.mutate()} disabled={resend.isPending}>
          Resend email
        </Button>
      )}
    </div>
  );
}

export function SessionGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
  const [openOn, setOpenOn] = useState<string | null>(null);
  const menuOpen = openOn === pathname; // a phone's menu folds away once another page opens
  const { data, error, isPending, refetch } = useMe();
  const logout = useMutation({
    mutationFn: () => api("/auth/logout", { method: "POST" }),
    onSettled: () => {
      setActiveOrganization(null);
      queryClient.clear();
      router.push("/login");
    },
  });

  const unauthorized = error instanceof ApiError && error.status === 401;
  const loggingOut = logout.isPending || logout.isSuccess || logout.isError;

  useEffect(() => {
    if (unauthorized && !loggingOut) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [unauthorized, loggingOut, router, pathname]);

  useEffect(() => {
    setActiveOrganization(data?.memberships[0]?.organization_id ?? null);
  }, [data]);

  if (isPending || unauthorized) {
    return <Loading className="p-8 text-slate">Loading your workspace…</Loading>;
  }
  if (error) {
    return (
      <div className="mx-auto max-w-md p-8">
        <p role="alert" className="text-danger">{error.message}</p>
        <Button className="mt-4" onClick={() => refetch()}>Try again</Button>
      </div>
    );
  }

  const membership = data.memberships[0];
  return (
    <>
      <Backdrop className="backdrop-live" />
      {data.user.email_verified ? null : <VerifyBanner />}
      <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 px-4 py-4 lg:flex-row lg:gap-8 lg:px-6">
        <aside className="glass-side shrink-0 rounded-2xl p-3 lg:sticky lg:top-4 lg:max-h-[calc(100vh-2rem)] lg:w-56 lg:self-start lg:overflow-y-auto">
          <div className="mb-3 lg:mb-6">
            <Brand href="/dashboard" />
          </div>
          <div className="mb-3 px-1 text-sm">
            <p className="truncate font-semibold">{membership?.organization_name ?? "No organization"}</p>
            <p className="truncate text-slate">
              {data.user.full_name}
              {membership ? ` · ${roleLabels[membership.role]}` : ""}
            </p>
          </div>
          <button
            type="button"
            aria-expanded={menuOpen}
            aria-controls="dashboard-menu"
            onClick={() => setOpenOn(menuOpen ? null : pathname)}
            className="mb-1 w-full rounded-md border border-line bg-surface px-3 py-2 text-sm font-medium lg:hidden"
          >
            {menuOpen ? "Close menu" : "Menu"}
          </button>
          <div id="dashboard-menu" className={`${menuOpen ? "block" : "hidden"} lg:contents`}>
          <DashboardNav />
          <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-3 lg:contents">
            <div className="flex items-center gap-2 lg:mt-4">
              <NotificationBell />
            </div>
            <ThemeToggle className="lg:mt-4" />
            <Button type="button" variant="secondary" size="sm" className="lg:mt-4" onClick={() => logout.mutate()} disabled={logout.isPending}>
              Log out
            </Button>
          </div>
          </div>
        </aside>
        <main key={pathname} className="page-in min-w-0 flex-1 pb-10">
          {membership ? (
            children
          ) : (
            <p className="panel border-dashed! p-4 text-slate">
              You aren&apos;t part of an organization yet. Open the invitation link from your email to join one, or{" "}
              <Link href="/register" className="underline">create your own</Link>.
            </p>
          )}
        </main>
      </div>
    </>
  );
}
