"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { ApiError, api } from "@/lib/api";
import type { KnowledgeDoc } from "@/lib/types";

const statusStyle = {
  ready: "bg-booked-soft text-ink",
  processing: "bg-hold-soft text-hold",
  failed: "bg-danger/10 text-danger",
} as const;
const kindLabel = { faq: "Question and answer", text: "Text", file: "File" } as const;

export function DocRow({ doc }: { doc: KnowledgeDoc }) {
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
    <li className="row-hover p-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-semibold">{doc.title}</p>
          <p className="text-sm text-slate">{kindLabel[doc.kind]} · {doc.chunk_count} {doc.chunk_count === 1 ? "section" : "sections"}</p>
        </div>
        <span className={`rounded px-2 py-0.5 text-xs ${statusStyle[doc.status]}`}>
          {doc.status === "ready" ? "Ready" : doc.status === "processing" ? "Processing" : "Failed"}
        </span>
      </div>
      {doc.error ? <p className="mt-1 text-sm text-danger">{doc.error}</p> : null}
      {error ? <div className="mt-2"><FormMessage>{error}</FormMessage></div> : null}
      {editing ? (
        <div className="mt-3 grid gap-3">
          <label htmlFor={`edit-${doc.id}`} className="sr-only">Content of {doc.title}</label>
          <textarea id={`edit-${doc.id}`} rows={6} value={content} onChange={(e) => setContent(e.target.value)} className="rounded-md border border-line bg-surface px-3 py-2.5 text-sm" />
          <div className="flex gap-3">
            <Button onClick={() => { setError(null); save.mutate(); }} disabled={save.isPending}>{save.isPending ? "Saving…" : "Save and re-index"}</Button>
            <Button variant="secondary" onClick={() => { setEditing(false); setContent(doc.content); }}>Cancel</Button>
          </div>
        </div>
      ) : (
        <div className="mt-2 flex gap-4 text-sm">
          <button type="button" className="underline" onClick={() => setEditing(true)} aria-label={`Edit ${doc.title}`}>Edit</button>
          <button type="button" className="underline" onClick={() => reindex.mutate()} aria-label={`Re-index ${doc.title}`}>Re-index</button>
          <button type="button" className="text-danger underline" onClick={() => remove.mutate()} aria-label={`Delete ${doc.title}`}>Delete</button>
        </div>
      )}
    </li>
  );
}
