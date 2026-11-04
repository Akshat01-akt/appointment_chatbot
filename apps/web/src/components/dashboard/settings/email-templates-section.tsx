"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api";
import { useEmailSettings } from "@/lib/queries";
import type { EmailBranding, EmailPreview, EmailTemplate, MailTestResult } from "@/lib/types";

const input = "rounded-md border border-line bg-surface px-3 py-2.5 text-sm";
const BRANDING_FIELDS = [
  ["clinic_name", "Clinic name in emails", "Defaults to your organization name"],
  ["sender_name", "Sender name", "Shown as the sender, for example Bright Smile Team"],
  ["support_email", "Support email", "Patients can reply or write here"],
  ["clinic_phone", "Phone", ""],
  ["clinic_website", "Website", "brightsmile.com"],
  ["clinic_address", "Address", ""],
  ["logo_url", "Logo web address", "https://…/logo.png (must be https)"],
] as const;

type BrandingDraft = Record<(typeof BRANDING_FIELDS)[number][0] | "primary_color", string>;

function toDraft(b: EmailBranding): BrandingDraft {
  return {
    clinic_name: b.clinic_name,
    sender_name: b.sender_name ?? "",
    support_email: b.support_email ?? "",
    clinic_phone: b.clinic_phone ?? "",
    clinic_website: b.clinic_website ?? "",
    clinic_address: b.clinic_address ?? "",
    logo_url: b.logo_url ?? "",
    primary_color: b.primary_color ?? "",
  };
}

function Branding({ branding }: { branding: EmailBranding }) {
  const queryClient = useQueryClient();
  const [draft, setDraft] = useState(() => toDraft(branding));
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const save = useMutation({
    mutationFn: () => api<EmailBranding>("/organizations/me/email-branding", { method: "PUT", body: draft }),
    onSuccess: async (updated) => {
      setDraft(toDraft(updated)); // shows what the server kept, for example a website with https:// added
      setSaved(true);
      await queryClient.invalidateQueries({ queryKey: ["email-settings"] });
      await queryClient.invalidateQueries({ queryKey: ["email-preview"] });
    },
    onError: (e) => setError(e.message),
  });
  const change = (name: keyof BrandingDraft, value: string) => {
    setDraft((d) => ({ ...d, [name]: value }));
    setSaved(false);
  };

  return (
    <form
      aria-label="Email branding"
      className="panel grid gap-4 p-4 sm:grid-cols-2"
      onSubmit={(e) => {
        e.preventDefault();
        setError(null);
        save.mutate();
      }}
    >
      <p className="text-sm text-slate sm:col-span-2">
        Everything here is optional. Anything left empty is simply left out of your emails.
      </p>
      {BRANDING_FIELDS.map(([name, label, hint]) => (
        <Field
          key={name}
          id={`brand-${name}`}
          label={label}
          placeholder={hint}
          value={draft[name]}
          onChange={(e) => change(name, e.target.value)}
        />
      ))}
      <div className="flex flex-col gap-1.5">
        <label htmlFor="brand-primary_color" className="text-sm font-medium">Brand colour</label>
        <div className="flex items-center gap-2">
          <input
            id="brand-primary_color"
            type="color"
            aria-label="Brand colour"
            value={draft.primary_color || "#0b7a6b"}
            onChange={(e) => change("primary_color", e.target.value)}
            className="h-10 w-14 cursor-pointer rounded-md border border-line bg-surface p-1"
          />
          <span className="text-sm text-slate">{draft.primary_color || "Default green"}</span>
          {draft.primary_color ? (
            <Button type="button" variant="secondary" size="sm" onClick={() => change("primary_color", "")}>
              Use default
            </Button>
          ) : null}
        </div>
      </div>
      <div className="flex flex-wrap items-center gap-3 sm:col-span-2">
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save branding"}</Button>
        {saved ? <span role="status" className="text-sm text-booked">Saved.</span> : null}
      </div>
      {error ? <div className="sm:col-span-2"><FormMessage>{error}</FormMessage></div> : null}
    </form>
  );
}

function useDebounced<T>(value: T, ms: number): T {
  const [debounced, setDebounced] = useState(value);
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), ms);
    return () => clearTimeout(timer);
  }, [value, ms]);
  return debounced;
}

type Notice = { tone: "success" | "error"; text: string } | null;

function Editor({
  template,
  message,
  setMessage,
}: {
  template: EmailTemplate;
  message: Notice;
  setMessage: (notice: Notice) => void;
}) {
  const queryClient = useQueryClient();
  const [subject, setSubject] = useState(template.subject);
  const [body, setBody] = useState(template.body);
  const subjectRef = useRef<HTMLInputElement>(null);
  const bodyRef = useRef<HTMLTextAreaElement>(null);
  const last = useRef<"subject" | "body">("body");
  const draft = useDebounced({ subject, body }, 400);
  const base = `/organizations/me/email-templates/${template.type}`;
  const changed = subject !== template.subject || body !== template.body;

  const preview = useQuery({
    queryKey: ["email-preview", template.type, draft.subject, draft.body],
    queryFn: () => api<EmailPreview>(`${base}/preview`, { body: draft }),
    placeholderData: keepPreviousData,
    retry: false,
  });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["email-settings"] });
  const save = useMutation({
    mutationFn: () => api<EmailTemplate>(base, { method: "PUT", body: { subject, body } }),
    onSuccess: async () => {
      await refresh();
      setMessage({ tone: "success", text: "Template saved. New emails will use it." });
    },
    onError: (e) => setMessage({ tone: "error", text: e.message }),
  });
  const reset = useMutation({
    mutationFn: () => api(base, { method: "DELETE" }),
    onSuccess: async () => {
      await refresh();
      setMessage({ tone: "success", text: "Back to the standard wording." });
    },
  });
  const test = useMutation({
    mutationFn: () => api<MailTestResult>(`${base}/test`, { body: { subject, body } }),
    onSuccess: (r) =>
      setMessage(r.ok ? { tone: "success", text: `Test email sent to ${r.sent_to}.` } : { tone: "error", text: r.error ?? "The test email could not be sent." }),
    onError: (e) => setMessage({ tone: "error", text: e.message }),
  });

  function insert(variable: string) {
    const token = `{{${variable}}}`;
    const useSubject = last.current === "subject";
    const el = useSubject ? subjectRef.current : bodyRef.current;
    const text = useSubject ? subject : body;
    const set = useSubject ? setSubject : setBody;
    const start = el?.selectionStart ?? text.length;
    const end = el?.selectionEnd ?? text.length;
    set(text.slice(0, start) + token + text.slice(end));
    setMessage(null);
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start + token.length, start + token.length);
    });
  }

  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div className="grid content-start gap-3">
        <Field
          id="tpl-subject"
          label="Subject"
          ref={subjectRef}
          value={subject}
          onFocus={() => (last.current = "subject")}
          onChange={(e) => {
            setSubject(e.target.value);
            setMessage(null);
          }}
        />
        <div className="flex flex-col gap-1.5">
          <label htmlFor="tpl-body" className="text-sm font-medium">Email text</label>
          <textarea
            id="tpl-body"
            ref={bodyRef}
            rows={16}
            value={body}
            onFocus={() => (last.current = "body")}
            onChange={(e) => {
              setBody(e.target.value);
              setMessage(null);
            }}
            className={`${input} font-mono leading-relaxed`}
          />
          <p className="text-xs text-slate">
            Use **bold** for bold, a blank line for a new paragraph and “- ” for bullet points. HTML is not allowed and is shown as plain text.
          </p>
        </div>
        <div>
          <p className="mb-1.5 text-sm font-medium">Insert a detail</p>
          <div className="flex flex-wrap gap-1.5">
            {template.variables.map((v) => (
              <button
                key={v}
                type="button"
                onClick={() => insert(v)}
                className="btn rounded-full border border-line bg-surface px-2.5 py-1 font-mono text-xs hover:border-booked hover:bg-booked-soft"
              >
                {`{{${v}}}`}
              </button>
            ))}
          </div>
          {template.required.length ? (
            <p className="mt-2 text-xs text-slate">Must include {template.required.map((r) => `{{${r}}}`).join(", ")}.</p>
          ) : null}
        </div>
        {message ? <FormMessage tone={message.tone === "success" ? "success" : undefined}>{message.text}</FormMessage> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="button" disabled={save.isPending || !changed} onClick={() => save.mutate()}>
            {save.isPending ? "Saving…" : "Save template"}
          </Button>
          <Button type="button" variant="secondary" disabled={test.isPending} onClick={() => test.mutate()}>
            {test.isPending ? "Sending…" : "Send test email"}
          </Button>
          {template.is_custom ? (
            <Button type="button" variant="danger-outline" disabled={reset.isPending} onClick={() => reset.mutate()}>
              Reset to default
            </Button>
          ) : null}
        </div>
      </div>

      <div className="grid content-start gap-2" aria-label="Preview">
        <p className="text-sm font-medium">Preview <span className="font-normal text-slate">(sample details)</span></p>
        {preview.isError ? (
          <FormMessage>{preview.error.message}</FormMessage>
        ) : preview.data ? (
          <>
            <p className="rounded-md border border-line bg-bg px-3 py-2 text-sm">
              <span className="text-slate">Subject: </span>
              <span data-testid="preview-subject">{preview.data.subject}</span>
            </p>
            <iframe
              title="Email preview"
              sandbox=""
              srcDoc={preview.data.html}
              className="h-[34rem] w-full rounded-md border border-line bg-white"
            />
          </>
        ) : (
          <Loading className="text-slate">Preparing preview…</Loading>
        )}
      </div>
    </div>
  );
}

export function EmailTemplatesSection() {
  const settings = useEmailSettings(true);
  const [selected, setSelected] = useState("email_verification");
  const [message, setMessage] = useState<Notice>(null); // kept here: the editor restarts after a save

  if (settings.isPending) return <Loading className="text-slate">Loading…</Loading>;
  if (settings.isError) return <FormMessage>{settings.error.message}</FormMessage>;
  const { branding, templates } = settings.data;
  const current = templates.find((t) => t.type === selected) ?? templates[0];

  return (
    <div className="grid gap-5">
      <p className="max-w-2xl text-sm text-slate">
        Choose how your emails look and what they say. Each clinic has its own wording. Anything you do not change uses
        our standard wording.
      </p>
      <Branding branding={branding} />
      <div className="panel grid gap-4 p-4">
        <div role="tablist" aria-label="Email templates" className="flex flex-wrap gap-2">
          {templates.map((t) => (
            <button
              key={t.type}
              role="tab"
              type="button"
              aria-selected={t.type === current.type}
              onClick={() => {
                setSelected(t.type);
                setMessage(null);
              }}
              className={`rounded-full px-4 py-1.5 text-sm transition-all duration-200 hover:-translate-y-0.5 ${
                t.type === current.type ? "bg-booked-soft font-semibold shadow-sm ring-1 ring-booked/40" : "text-slate hover:bg-bg"
              }`}
            >
              {t.name}
              {t.is_custom ? <span className="ml-1.5 text-xs text-booked">· customised</span> : null}
            </button>
          ))}
        </div>
        <Editor
          key={`${current.type}:${current.is_custom}:${current.subject}:${current.body}`}
          template={current}
          message={message}
          setMessage={setMessage}
        />
      </div>
    </div>
  );
}
