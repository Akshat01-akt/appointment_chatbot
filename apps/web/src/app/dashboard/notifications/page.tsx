"use client";

import { useInfiniteQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";

import { PageHeader } from "@/components/dashboard/page-header";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { enablePush, onForegroundMessage, pushState, type PushState } from "@/lib/push";
import type { NotificationPage } from "@/lib/types";

const when = (iso: string) =>
  new Date(iso).toLocaleString(undefined, { weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });

/** Every notification for this login, newest first, with a filter for unread and the push switch. */
export default function NotificationsPage() {
  const client = useQueryClient();
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [push, setPush] = useState<PushState>("unconfigured");
  const [problem, setProblem] = useState<string | null>(null);

  const list = useInfiniteQuery({
    queryKey: ["notifications", "page", unreadOnly],
    queryFn: ({ pageParam }) =>
      api<NotificationPage>(`/notifications?limit=50${unreadOnly ? "&unread=true" : ""}${pageParam ? `&cursor=${encodeURIComponent(pageParam)}` : ""}`),
    initialPageParam: "",
    getNextPageParam: (last) => last.next_cursor ?? undefined,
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
    void pushState().then(setPush);
    return onForegroundMessage(() => void client.invalidateQueries({ queryKey: ["notifications"] }));
  }, [client]);

  const items = list.data?.pages.flatMap((p) => p.items) ?? [];
  const anyUnread = items.some((n) => !n.read);
  return (
    <>
      <PageHeader title="Notifications" description="Bookings, cancellations and patients who asked for a person." />
      <div className="mb-4 flex flex-wrap items-center gap-2">
        <Button type="button" size="sm" variant={unreadOnly ? "secondary" : "primary"} onClick={() => setUnreadOnly(false)}>
          All
        </Button>
        <Button type="button" size="sm" variant={unreadOnly ? "primary" : "secondary"} onClick={() => setUnreadOnly(true)}>
          Unread
        </Button>
        <span className="flex-1" />
        {anyUnread ? (
          <Button type="button" size="sm" variant="secondary" onClick={() => readAll.mutate()} disabled={readAll.isPending}>
            Mark all read
          </Button>
        ) : null}
      </div>

      <section className="panel mb-4 p-4 text-sm" aria-label="Push messages">
        {push === "on" ? <p className="text-slate">Push messages are on for this browser.</p> : null}
        {push === "off" ? (
          <div className="flex flex-wrap items-center gap-3">
            <p className="text-slate">Get a message on this device when something happens, even with the site closed.</p>
            <Button type="button" size="sm" onClick={() => turnOn.mutate()} disabled={turnOn.isPending}>
              Turn on push messages
            </Button>
          </div>
        ) : null}
        {push === "blocked" ? <p className="text-slate">Push is blocked in your browser settings for this site.</p> : null}
        {push === "unsupported" || push === "unconfigured" ? <p className="text-slate">Push messages are not available in this browser.</p> : null}
        {problem ? <p role="alert" className="mt-2 text-danger">{problem}</p> : null}
      </section>

      {list.isPending ? <p className="text-slate">Loading…</p> : null}
      {list.isError ? <p role="alert" className="text-danger">Could not load notifications.</p> : null}
      {list.isSuccess && items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-line p-4 text-slate">{unreadOnly ? "You are all caught up." : "Nothing yet."}</p>
      ) : null}
      <ul className="space-y-2">
        {items.map((n) => (
          <li key={n.id}>
            <Link
              href={n.link || "/dashboard"}
              onClick={() => {
                if (!n.read) read.mutate(n.id);
              }}
              className={`panel block px-4 py-3 text-sm hover:bg-booked-soft ${n.read ? "text-slate" : "text-ink"}`}
            >
              <span className="flex items-start justify-between gap-3">
                <span className="font-semibold">{n.title}</span>
                {n.read ? null : <span aria-label="Unread" className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-danger" />}
              </span>
              <span className="block">{n.body}</span>
              <span className="block text-xs text-slate">{when(n.created_at)}</span>
            </Link>
          </li>
        ))}
      </ul>
      {list.hasNextPage ? (
        <Button type="button" variant="secondary" className="mt-4" onClick={() => list.fetchNextPage()} disabled={list.isFetchingNextPage}>
          {list.isFetchingNextPage ? "Loading…" : "Load more"}
        </Button>
      ) : null}
    </>
  );
}
