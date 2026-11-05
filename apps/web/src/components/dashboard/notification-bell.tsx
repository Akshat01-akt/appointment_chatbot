"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";

import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { enablePush, currentToken, onForegroundMessage, pushState, type PushState } from "@/lib/push";
import type { NotificationPage } from "@/lib/types";

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** Bell with the unread count, the latest events, and a switch for push messages on this browser. */
export function NotificationBell() {
  const client = useQueryClient();
  const [open, setOpen] = useState(false);
  const [push, setPush] = useState<PushState>("unconfigured");
  const [problem, setProblem] = useState<string | null>(null);
  const button = useRef<HTMLButtonElement>(null);
  const [spot, setSpot] = useState({ top: 8, left: 8 });

  const count = useQuery({
    queryKey: ["notifications", "count"],
    queryFn: () => api<{ count: number }>("/notifications/unread-count"),
    refetchInterval: 30_000,
    retry: false,
  });
  const list = useQuery({
    queryKey: ["notifications", "list"],
    queryFn: () => api<NotificationPage>("/notifications?limit=15"),
    enabled: open,
    retry: false,
  });
  const refresh = () => client.invalidateQueries({ queryKey: ["notifications"] });

  const read = useMutation({ mutationFn: (id: string) => api(`/notifications/${id}/read`, { method: "POST" }), onSuccess: refresh });
  const readAll = useMutation({ mutationFn: () => api("/notifications/read-all", { method: "POST" }), onSuccess: refresh });
  const turnOn = useMutation({
    mutationFn: async () => {
      const token = await enablePush();
      if (!token) throw new Error("Notifications were not allowed in this browser.");
      await api("/notifications/devices", { method: "PUT", body: { token, platform: "web" } });
    },
    onSuccess: () => {
      setProblem(null);
      void pushState().then(setPush);
    },
    onError: (e: Error) => setProblem(e.message),
  });

  useEffect(() => {
    void pushState().then(async (state) => {
      setPush(state);
      // Already allowed in this browser: make sure the server knows this login's token.
      if (state === "on") {
        const token = await currentToken().catch(() => null);
        if (token) await api("/notifications/devices", { method: "PUT", body: { token, platform: "web" } }).catch(() => {});
      }
    });
    // A message while the page is open: refresh the bell instead of waiting for the next check.
    return onForegroundMessage(() => void client.invalidateQueries({ queryKey: ["notifications"] }));
  }, [client]);

  const unread = count.data?.count ?? 0;
  return (
    <div className="relative">
      <button
        ref={button}
        type="button"
        onClick={() => {
          // The sidebar scrolls and would clip the list, so the list is placed on the page itself.
          const r = button.current?.getBoundingClientRect();
          if (r) {
            const wide = window.innerWidth >= 640;
            setSpot({
              top: wide ? Math.max(8, Math.min(r.top, window.innerHeight - 440)) : r.bottom + 8,
              left: wide ? Math.min(r.right + 8, window.innerWidth - 328) : 8,
            });
          }
          setOpen((o) => !o);
        }}
        aria-expanded={open}
        aria-label={unread > 0 ? `Notifications, ${unread} unread` : "Notifications"}
        className="btn relative grid h-9 w-9 place-items-center rounded-xl border border-line bg-surface text-ink shadow-sm hover:border-booked hover:bg-booked-soft"
      >
        <svg viewBox="0 0 24 24" className="h-5 w-5" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden>
          <path d="M6 8a6 6 0 1112 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 003.4 0" />
        </svg>
        {unread > 0 ? (
          <span className="absolute -right-1 -top-1 inline-grid min-w-5 place-items-center rounded-full bg-danger px-1 text-xs font-semibold text-on-btn">
            {unread > 99 ? "99+" : unread}
          </span>
        ) : null}
      </button>
      {open
        ? createPortal(
            <>
              <div className="fixed inset-0 z-40" onClick={() => setOpen(false)} aria-hidden />
              <div
                role="dialog"
                aria-label="Notifications"
                style={{ position: "fixed", top: spot.top, left: spot.left }}
                className="panel z-50 w-80 max-w-[calc(100vw-1rem)] p-3 shadow-lg"
              >
          <div className="mb-2 flex items-center justify-between">
            <h2 className="font-display text-base font-bold">Notifications</h2>
            {unread > 0 ? (
              <Button type="button" variant="secondary" size="sm" onClick={() => readAll.mutate()} disabled={readAll.isPending}>
                Mark all read
              </Button>
            ) : null}
          </div>
          <ul className="max-h-80 space-y-1 overflow-y-auto">
            {list.data?.items.length === 0 ? <li className="py-3 text-sm text-slate">Nothing yet.</li> : null}
            {list.data?.items.map((n) => (
              <li key={n.id}>
                <Link
                  href={n.link || "/dashboard"}
                  onClick={() => {
                    if (!n.read) read.mutate(n.id);
                    setOpen(false);
                  }}
                  className={`block rounded-lg px-2 py-2 text-sm hover:bg-booked-soft ${n.read ? "text-slate" : "bg-booked-soft/40 text-ink"}`}
                >
                  <span className="block font-semibold">{n.title}</span>
                  <span className="block">{n.body}</span>
                  <span className="block text-xs text-slate">{when(n.created_at)}</span>
                </Link>
              </li>
            ))}
          </ul>
          <Link href="/dashboard/notifications" onClick={() => setOpen(false)} className="mt-2 block text-center text-sm font-semibold text-booked hover:underline">
            See all notifications
          </Link>
          {push === "off" ? (
            <Button type="button" size="sm" className="mt-3 w-full" onClick={() => turnOn.mutate()} disabled={turnOn.isPending}>
              Turn on push messages
            </Button>
          ) : null}
          {push === "on" ? <p className="mt-3 text-xs text-slate">Push messages are on for this browser.</p> : null}
          {push === "blocked" ? <p className="mt-3 text-xs text-slate">Push is blocked in your browser settings for this site.</p> : null}
          {problem ? <p role="alert" className="mt-2 text-xs text-danger">{problem}</p> : null}
              </div>
            </>,
            document.body,
          )
        : null}
    </div>
  );
}
