"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { FormMessage } from "@/components/auth-shell";
import { LinkButton } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useMe } from "@/lib/queries";

/**
 * Redeems the single-use `token` query parameter once. With `requiresLogin`, the token is only
 * sent after a session exists, so it is never spent on a request that would fail.
 */
export function TokenAction({
  endpoint,
  pending,
  success,
  requiresLogin = false,
}: {
  endpoint: string;
  pending: string;
  success: string;
  requiresLogin?: boolean;
}) {
  const searchParams = useSearchParams();
  const pathname = usePathname();
  const token = searchParams.get("token");
  const queryClient = useQueryClient();
  const me = useMe(requiresLogin);
  const started = useRef<string | null>(null);
  const mutation = useMutation({
    mutationFn: () => api(endpoint, { body: { token } }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["me"] }),
  });
  const { mutate } = mutation;
  const ready = !requiresLogin || me.isSuccess;

  useEffect(() => {
    if (token && ready && started.current !== token) {
      started.current = token; // tokens are single use: never send the same one twice
      mutate();
    }
  }, [token, ready, mutate]);

  if (!token) return <FormMessage>This link is incomplete. Open it from the email we sent you.</FormMessage>;

  if (requiresLogin && me.isError) {
    const next = encodeURIComponent(`${pathname}?token=${token}`);
    return (
      <>
        <FormMessage>Log in first, then we&apos;ll finish this for you.</FormMessage>
        <div className="mt-4 flex flex-wrap gap-3">
          <LinkButton href={`/login?next=${next}`}>Log in</LinkButton>
          <LinkButton href={`/register?next=${next}`} variant="secondary">Create an account</LinkButton>
        </div>
      </>
    );
  }
  if (mutation.isError) {
    return (
      <>
        <FormMessage>{mutation.error.message}</FormMessage>
        <p className="mt-4 text-sm">
          <Link href="/dashboard" className="underline">Go to your dashboard</Link>, where you can request a new
          verification email, then open this link again.
        </p>
      </>
    );
  }
  if (mutation.isSuccess) {
    return (
      <>
        <FormMessage tone="success">{success}</FormMessage>
        <LinkButton href="/dashboard" className="mt-4">Continue to dashboard</LinkButton>
      </>
    );
  }
  return <p className="text-slate">{pending}</p>;
}
