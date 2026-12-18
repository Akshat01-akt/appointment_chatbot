"use client";

import { useMutation } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";

import { drop } from "@/components/animations/presets";
import { FormMessage } from "@/components/auth-shell";
import { PageHeader } from "@/components/dashboard/page-header";
import { AddKnowledge } from "@/components/dashboard/knowledge/add-forms";
import { DocRow } from "@/components/dashboard/knowledge/doc-row";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";
import { useKnowledge } from "@/lib/queries";
import type { SearchHit } from "@/lib/types";
import { Loading } from "@/components/ui/loading";

function KnowledgeView() {
  const docs = useKnowledge();
  const suggested = useSearchParams().get("question") ?? ""; // from "Add answer" on the overview
  const [adding, setAdding] = useState(suggested !== "");
  const [query, setQuery] = useState("");
  const search = useMutation({
    mutationFn: () => api<SearchHit[]>("/knowledge/search", { body: { query } }),
  });

  return (
    <>
      <PageHeader title="Knowledge" description="What your receptionist knows. It answers only from this and your services, never from guesses." />

      {docs.isPending ? (
        <Loading className="text-slate">Loading knowledge…</Loading>
      ) : docs.isError ? (
        <FormMessage>{docs.error.message}</FormMessage>
      ) : docs.data.length === 0 ? (
        <div className="panel flex items-center gap-4 border-dashed! p-5 text-slate">
          <span aria-hidden className="empty-orb" />
          <p>Nothing here yet. Add the questions customers ask most, your policies, or upload a price list.</p>
        </div>
      ) : (
        <ul className="divide-y divide-line panel">
          {docs.data.map((d, i) => <DocRow key={`${d.id}-${d.status}-${d.chunk_count}`} index={i} doc={d} />)}
        </ul>
      )}

      <div className="mt-6">
        <AnimatePresence mode="wait" initial={false}>
          {adding ? (
            <motion.div key="form" {...drop}>
              <AddKnowledge onDone={() => setAdding(false)} initialQuestion={suggested} />
            </motion.div>
          ) : (
            <motion.div key="add" {...drop}>
              <Button onClick={() => setAdding(true)}>Add knowledge</Button>
            </motion.div>
          )}
        </AnimatePresence>
      </div>

      <section aria-labelledby="try" className="mt-10 max-w-2xl">
        <h2 id="try" className="mb-1 font-display text-xl font-bold">Test a question</h2>
        <p className="mb-3 text-sm text-slate">See which passages the receptionist would find for a customer question.</p>
        <form onSubmit={(e) => { e.preventDefault(); if (query.trim()) search.mutate(); }} className="flex items-end gap-2">
          <div className="flex-1"><Field id="kb-test" label="Customer question" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
          <Button type="submit" disabled={search.isPending}>Search</Button>
        </form>
        {search.isError ? <div className="mt-3"><FormMessage>{search.error instanceof ApiError ? search.error.message : "Search failed."}</FormMessage></div> : null}
        {search.data ? (
          search.data.length === 0 ? (
            <p className="mt-3 rounded-md border border-dashed border-line p-3 text-sm text-slate">
              Nothing found. The receptionist would say it doesn&apos;t know and offer a team member. Add an answer above to fix that.
            </p>
          ) : (
            <ul className="mt-3 grid gap-2">
              {search.data.map((h, i) => (
                <motion.li
                  key={i}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ duration: 0.3, delay: i * 0.08 }}
                  className="glow rounded-md border border-line bg-surface p-3 text-sm"
                >
                  <p className="font-semibold">{h.title}</p>
                  <p className="mt-1 text-slate">{h.text}</p>
                </motion.li>
              ))}
            </ul>
          )
        ) : null}
      </section>
    </>
  );
}

export default function KnowledgePage() {
  return (
    <Suspense>
      <KnowledgeView />
    </Suspense>
  );
}
