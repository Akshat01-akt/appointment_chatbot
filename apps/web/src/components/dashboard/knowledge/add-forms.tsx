"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError, api } from "@/lib/api";

const area = "rounded-md border border-line bg-surface px-3 py-2.5 text-sm";

function useAdd(onDone: () => void) {
  const queryClient = useQueryClient();
  const [error, setError] = useState<string | null>(null);
  const run = useMutation({
    mutationFn: (request: () => Promise<unknown>) => request(),
    onSuccess: () => {
      setError(null);
      queryClient.invalidateQueries({ queryKey: ["knowledge"] });
      onDone();
    },
    onError: (e) => setError(e instanceof ApiError ? (e.details?.map((d) => d.message).join(" ") ?? e.message) : "Could not add this."),
  });
  return { run, error };
}

export function AddKnowledge({ onDone, initialQuestion = "" }: { onDone: () => void; initialQuestion?: string }) {
  const [tab, setTab] = useState<"faq" | "text" | "file">("faq");
  const [question, setQuestion] = useState(initialQuestion);
  const [answer, setAnswer] = useState("");
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");
  const fileRef = useRef<HTMLInputElement>(null);
  const { run, error } = useAdd(onDone);

  function submit() {
    if (tab === "faq") run.mutate(() => api("/knowledge/documents", { body: { kind: "faq", question, answer } }));
    else if (tab === "text") run.mutate(() => api("/knowledge/documents", { body: { kind: "text", title, content } }));
    else {
      const file = fileRef.current?.files?.[0];
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      run.mutate(async () => {
        const response = await fetch("/api/v1/knowledge/documents/upload", { method: "POST", body: form, credentials: "same-origin" });
        if (!response.ok) {
          const data = await response.json().catch(() => null);
          throw new ApiError(response.status, data?.error?.code ?? "upload_failed", data?.error?.message ?? "Upload failed.");
        }
      });
    }
  }

  const tabs = [["faq", "Question and answer"], ["text", "Text"], ["file", "File"]] as const;
  return (
    <div className="form-stagger grid gap-4 panel p-4">
      <h2 className="font-display text-lg font-bold">Add knowledge</h2>
      <div role="tablist" aria-label="Kind of knowledge" className="flex gap-2">
        {tabs.map(([id, label]) => (
          <button key={id} role="tab" type="button" aria-selected={tab === id} onClick={() => setTab(id)}
            className={`rounded-full px-4 py-1.5 text-sm transition-all duration-200 hover:-translate-y-0.5 ${tab === id ? "bg-booked-soft font-semibold ring-1 ring-booked/40 shadow-sm" : "text-slate hover:bg-bg"}`}>
            {label}
          </button>
        ))}
      </div>
      {error ? <FormMessage>{error}</FormMessage> : null}
      {tab === "faq" ? (
        <>
          <Field id="kb-question" label="Question customers ask" value={question} onChange={(e) => setQuestion(e.target.value)} />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="kb-answer" className="text-sm font-medium">Your answer</label>
            <textarea id="kb-answer" rows={3} className={area} value={answer} onChange={(e) => setAnswer(e.target.value)} />
          </div>
        </>
      ) : tab === "text" ? (
        <>
          <Field id="kb-title" label="Title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <div className="flex flex-col gap-1.5">
            <label htmlFor="kb-content" className="text-sm font-medium">Content</label>
            <textarea id="kb-content" rows={6} className={area} value={content} onChange={(e) => setContent(e.target.value)} />
          </div>
        </>
      ) : (
        <div className="flex flex-col gap-1.5">
          <label htmlFor="kb-file" className="text-sm font-medium">PDF, Word or text file (.pdf, .docx, .txt, .md, up to 5 MB)</label>
          <input id="kb-file" ref={fileRef} type="file" accept=".pdf,.docx,.txt,.md" aria-describedby="kb-file-note" className="text-sm" />
          <p id="kb-file-note" className="text-sm text-slate">Patients can be told anything in this file, so leave out private or internal material. Scanned pages cannot be read.</p>
        </div>
      )}
      <div className="flex gap-3">
        <Button onClick={submit} disabled={run.isPending}>{run.isPending ? "Adding…" : "Add"}</Button>
        <Button variant="secondary" onClick={onDone}>Cancel</Button>
      </div>
    </div>
  );
}
