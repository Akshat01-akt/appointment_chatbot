"use client";

import { useQuery } from "@tanstack/react-query";
import Link from "next/link";

import { api } from "@/lib/api";

type Insights = {
  days: number;
  chats: number;
  handed_to_person: number;
  unanswered: { conversation_id: string; question: string; reason: string }[];
};

/** How Maya did lately, plus the questions she passed to a person with a one-click way to teach her the answer. */
export function MayaInsights() {
  const insights = useQuery({
    queryKey: ["insights"],
    queryFn: () => api<Insights>("/conversations/insights"),
    retry: false, // quietly absent for roles that cannot read conversations
  });
  if (!insights.data) return null;
  const { chats, handed_to_person: handed, unanswered, days } = insights.data;
  const solo = chats - handed;

  return (
    <section aria-labelledby="maya-insights" className="mt-8 max-w-3xl">
      <h2 id="maya-insights" className="font-display text-xl font-bold">How Maya did, last {days} days</h2>
      <p className="mt-1 text-sm text-slate">
        {chats === 0
          ? "No patient chats yet."
          : `${chats} chat${chats === 1 ? "" : "s"}: Maya handled ${solo} on her own and passed ${handed} to a person.`}
      </p>
      {unanswered.length > 0 ? (
        <>
          <h3 className="mt-4 text-sm font-semibold">Questions Maya could not answer</h3>
          <ul className="mt-2 divide-y divide-line panel">
            {unanswered.slice(0, 5).map((u) => (
              <li key={u.conversation_id} className="flex flex-wrap items-center justify-between gap-2 p-3">
                <div className="min-w-0">
                  <p className="break-words font-medium">{u.question || "(no message)"}</p>
                  {u.reason ? <p className="text-sm text-slate">{u.reason}</p> : null}
                </div>
                <Link
                  href={`/dashboard/knowledge?question=${encodeURIComponent(u.question)}`}
                  className="shrink-0 text-sm font-medium underline"
                >
                  Add answer
                </Link>
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </section>
  );
}
