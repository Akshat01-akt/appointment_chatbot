"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { useState } from "react";

import { drop } from "@/components/animations/presets";
import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import type { KnowledgeDoc } from "@/lib/types";

const kindLabel = { faq: "Question and answer", text: "Text", file: "File" } as const;
const kindGlyph = { faq: "?", text: "¶", file: "↑" } as const;

export function DocRow({ doc, index = 0 }: { doc: KnowledgeDoc; index?: number }) {
  const queryClient = useQueryClient();
  const [editing, setEditing] = useState(false);
  const [content, setContent] = useState(doc.content);
  const [error, setError] = useState<string | null>(null);
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["knowledge"] });
  const onError = (e: unknown) => setError(e instanceof ApiError ? e.message : "Something went wrong.");

  const reindex = useMutation({ mutationFn: () => api(`/knowledge/documents/${doc.id}/reindex`, { method: "POST" }), onSuccess: refresh, onError });
  const remove = useMutation({ mutationFn: () => api(`/knowledge/documents/${doc.id}`, { method: "DELETE" }), onSuccess: refresh, onError });
  const save = useMutation({
    mutationFn: () => api(`/knowledge/documents/${doc.id}`, { method: "PATCH", body: { content } }),
    onSuccess: () => { setEditing(false); refresh(); },
    onError,
  });

  return (
    <motion.li
      initial={{ opacity: 0, x: -16 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.35, delay: index * 0.05, ease: [0.2, 0.7, 0.2, 1] }}
      className="row-hover p-4"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex min-w-0 items-center gap-3">
          <span aria-hidden className="kind-tile">{kindGlyph[doc.kind]}</span>
          <div className="min-w-0">
            <p className="truncate font-semibold">{doc.title}</p>
            <p className="text-sm text-slate">{kindLabel[doc.kind]} · {doc.chunk_count} {doc.chunk_count === 1 ? "section" : "sections"}</p>
          </div>
        </div>
        <span className="status-pill" data-state={doc.status}>
          {doc.status === "ready" ? "Ready" : doc.status === "processing" ? "Processing" : "Failed"}
        </span>
      </div>
      {doc.error ? <p className="mt-1 text-sm text-danger">{doc.error}</p> : null}
      {error ? <div className="mt-2"><FormMessage>{error}</FormMessage></div> : null}
      <AnimatePresence mode="wait" initial={false}>
      {editing ? (
        <motion.div key="edit" {...drop} className="mt-3 grid gap-3">
          <label htmlFor={`edit-${doc.id}`} className="sr-only">Content of {doc.title}</label>
          <textarea id={`edit-${doc.id}`} rows={6} value={content} onChange={(e) => setContent(e.target.value)} className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm" />
          <div className="flex gap-3">
            <Button onClick={() => { setError(null); save.mutate(); }} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save changes"}</Button>
            <Button variant="secondary" onClick={() => { setEditing(false); setContent(doc.content); }}>Cancel</Button>
          </div>
        </motion.div>
      ) : (
        <motion.div key="actions" {...drop} className="mt-2 flex gap-4 text-sm">
          <Button type="button" variant="secondary" size="sm" onClick={() => setEditing(true)} aria-label={`Edit ${doc.title}`}>Edit</Button>
          <Button type="button" variant="ghost" size="sm" onClick={() => reindex.mutate()} aria-label={`Refresh ${doc.title}`} title="Re-read this text so Maya uses the latest version">Refresh</Button>
          <Button type="button" variant="danger-outline" size="sm" onClick={() => remove.mutate()} aria-label={`Delete ${doc.title}`}>Delete</Button>
        </motion.div>
      )}
      </AnimatePresence>
    </motion.li>
  );
}
