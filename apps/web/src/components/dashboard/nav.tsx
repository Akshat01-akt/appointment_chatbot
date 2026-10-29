"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { api } from "@/lib/api";

const items = [
  { href: "/dashboard", label: "Overview" },
  { href: "/dashboard/calendar", label: "Calendar" },
  { href: "/dashboard/services", label: "Services" },
  { href: "/dashboard/staff", label: "Staff" },
  { href: "/dashboard/receptionist", label: "Receptionist" },
  { href: "/dashboard/knowledge", label: "Knowledge" },
  { href: "/dashboard/conversations", label: "Conversations" },
  { href: "/dashboard/settings", label: "Settings" },
];

export function DashboardNav() {
  const pathname = usePathname();
  // Patient chats waiting for a person; checked every 20 s, and quietly absent if the role cannot read them.
  const { data: waiting } = useQuery({
    queryKey: ["needs-attention"],
    queryFn: () => api<{ count: number }>("/conversations/needs-attention"),
    refetchInterval: 20_000,
    retry: false,
  });
  const count = waiting?.count ?? 0;
  return (
    <nav aria-label="Dashboard" className="flex gap-1 overflow-x-auto lg:flex-col">
      {items.map((item) => {
        const active = pathname === item.href;
        return (
          <Link
            key={item.href}
            href={item.href}
            aria-current={active ? "page" : undefined}
            className={`nav-link whitespace-nowrap rounded-md px-3 py-2 text-sm font-medium ${
              active ? "bg-booked-soft text-ink" : "text-slate hover:bg-bg hover:text-ink"
            }`}
          >
            {item.label}
            {item.href === "/dashboard/conversations" && count > 0 ? (
              <span
                aria-label={`${count} waiting for you`}
                className="ml-2 inline-grid min-w-5 place-items-center rounded-full bg-danger px-1.5 text-xs font-semibold text-on-btn"
              >
                {count}
              </span>
            ) : null}
          </Link>
        );
      })}
    </nav>
  );
}
