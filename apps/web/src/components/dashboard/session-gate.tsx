"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";

import { DashboardNav } from "@/components/dashboard/nav";
import { Backdrop } from "@/components/ui/backdrop";
import { ThemeToggle } from "@/components/theme-toggle";
import { Brand } from "@/components/ui/brand";
import { Button } from "@/components/ui/button";
import { ApiError, api, setActiveOrganization } from "@/lib/api";
import { useMe } from "@/lib/queries";
import { roleLabels } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

function VerifyBanner() {
  const resend = useMutation({ mutationFn: () => api("/auth/resend-verification", { method: "POST" }) });
  return (
    <div className="bg-hold-soft px-4 py-2 text-center text-sm text-hold" role="status">
      Verify your email to invite teammates. We sent a link to your inbox.{" "}
      {resend.isSuccess ? (
        "Sent again."
      ) : (
        <button type="button" className="font-semibold underline" onClick={() => resend.mutate()} disabled={resend.isPending}>
          Resend email
        </button>
      )}
    </div>
  );
}

export function SessionGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const queryClient = useQueryClient();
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
      <Backdrop className="backdrop-calm" />
      {data.user.email_verified ? null : <VerifyBanner />}
      <div className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 px-4 py-4 lg:flex-row lg:gap-8 lg:px-6">
        <aside className="shrink-0 border-b border-line pb-3 lg:w-52 lg:border-b-0 lg:pb-0">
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
          <DashboardNav />
          <ThemeToggle className="mt-4" />
          <button
            type="button"
            onClick={() => logout.mutate()}
            disabled={logout.isPending}
            className="mt-4 px-3 text-sm text-slate hover:underline"
          >
            Log out
          </button>
        </aside>
        <main key={pathname} className="page-in min-w-0 flex-1 pb-10">
          {membership ? (
            children
          ) : (
            <p className="rounded-lg border border-dashed border-line p-4 text-slate">
              You aren&apos;t part of an organization yet. Open the invitation link from your email to join one, or{" "}
              <Link href="/register" className="underline">create your own</Link>.
            </p>
          )}
        </main>
      </div>
    </>
  );
}
