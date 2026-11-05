"use client";

import { useMutation } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import { currentToken, enablePush, pushState, type PushState } from "@/lib/push";

/** For a signed-in patient: get a push message when a visit is booked, moved or cancelled. */
export function NotifyButton({ slug }: { slug: string }) {
  const [state, setState] = useState<PushState>("unconfigured");
  const register = (token: string) =>
    api(`/public/${encodeURIComponent(slug)}/patient/device`, { method: "PUT", body: { token, platform: "web" } });

  useEffect(() => {
    void pushState().then(async (s) => {
      setState(s);
      if (s === "on") {
        const token = await currentToken().catch(() => null);
        if (token) await register(token).catch(() => {});
      }
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [slug]);

  const turnOn = useMutation({
    mutationFn: async () => {
      const token = await enablePush();
      if (!token) throw new Error("not allowed");
      await register(token);
    },
    onSettled: () => void pushState().then(setState),
  });

  if (state !== "off") return null;
  return (
    <button
      type="button"
      onClick={() => turnOn.mutate()}
      disabled={turnOn.isPending}
      className="btn rounded-full border border-line bg-surface px-3 py-1.5 text-sm font-medium text-ink shadow-sm hover:border-booked hover:bg-booked-soft"
    >
      Get appointment alerts
    </button>
  );
}
