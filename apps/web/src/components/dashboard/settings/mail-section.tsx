"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import { z } from "zod";

import { FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { Loading } from "@/components/ui/loading";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";
import { useMailSettings } from "@/lib/queries";
import type { MailSettings, MailTestResult } from "@/lib/types";
import { formatDateTime } from "@/lib/time";

const schema = z.object({
  provider: z.enum(["gmail", "outlook", "custom"]),
  username: z.string().min(1, "Enter the email address you send from."),
  password: z.string(),
  from_name: z.string(),
  from_email: z.string(),
  smtp_host: z.string(),
  smtp_port: z.string(),
  smtp_security: z.enum(["starttls", "ssl"]),
});
type Values = z.infer<typeof schema>;

const providerNames = { gmail: "Gmail", outlook: "Outlook / Microsoft 365", custom: "Another mail server" } as const;

function defaults(saved: MailSettings | null | undefined): Values {
  return {
    provider: saved?.provider ?? "gmail",
    username: saved?.username ?? "",
    password: "",
    from_name: saved?.from_name ?? "",
    from_email: saved?.provider === "custom" ? saved.from_email : "",
    smtp_host: saved?.provider === "custom" ? saved.smtp_host : "",
    smtp_port: saved?.provider === "custom" ? String(saved.smtp_port) : "587",
    smtp_security: saved?.smtp_security ?? "starttls",
  };
}

export function MailSection({ timeZone }: { timeZone: string }) {
  const mail = useMailSettings(true);
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);
  const [test, setTest] = useState<MailTestResult | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    reset,
    control,
    formState: { errors, isDirty },
  } = useForm<Values>({ resolver: zodResolver(schema), values: defaults(mail.data) });
  const provider = useWatch({ control, name: "provider" });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["mail-settings"] });

  const save = useMutation({
    mutationFn: (v: Values) =>
      api<MailSettings>("/organizations/me/mail", {
        method: "PUT",
        body: {
          provider: v.provider,
          username: v.username,
          password: v.password || undefined,
          from_name: v.from_name || undefined,
          ...(v.provider === "custom"
            ? { from_email: v.from_email, smtp_host: v.smtp_host, smtp_port: Number(v.smtp_port), smtp_security: v.smtp_security }
            : {}),
        },
      }),
    onSuccess: (updated) => {
      queryClient.setQueryData(["mail-settings"], updated);
      reset(defaults(updated));
      setSaved(true);
    },
    onError: (error) => setFormError(applyApiError(error, setError)),
  });
  const sendTest = useMutation({
    mutationFn: () => api<MailTestResult>("/organizations/me/mail/test", { method: "POST" }),
    onSuccess: (result) => {
      setTest(result);
      refresh();
    },
    onError: (error) => setFormError(applyApiError(error, setError)),
  });
  const remove = useMutation({
    mutationFn: () => api("/organizations/me/mail", { method: "DELETE" }),
    onSuccess: () => {
      queryClient.setQueryData(["mail-settings"], null);
      reset(defaults(null));
      setTest(null);
      setSaved(false);
    },
  });

  if (mail.isPending) return <Loading className="text-slate">Loading…</Loading>;
  if (mail.isError) return <FormMessage>{mail.error.message}</FormMessage>;
  const current = mail.data;
  const input = "rounded-md border border-line bg-surface px-3 py-2.5 text-sm";

  return (
    <div className="grid max-w-xl gap-4">
      <p className="text-sm text-slate">
        Booking confirmations, reminders, sign-in codes and team invitations are sent from this address. Until you set it
        up, they are sent from our own address.
      </p>

      <div className="panel flex items-start gap-3 p-3 text-sm" role="status" aria-label="Mail status">
        <span aria-hidden className="live-dot mt-1.5" data-state={!current ? "paused" : current.status === "ok" ? "published" : current.status === "failed" ? "failed" : "draft"} />
        {!current ? (
          <p>Not set up. Emails go out from the platform address.</p>
        ) : current.status === "ok" ? (
          <p>
            <strong>Working.</strong> Sending as {current.from_email}
            {current.last_checked_at ? `. Last checked ${formatDateTime(current.last_checked_at, timeZone)}.` : "."}
          </p>
        ) : current.status === "failed" ? (
          <p className="text-danger">
            <strong>Not working.</strong> {current.last_error} Emails are still sent from the platform address until this is fixed.
          </p>
        ) : (
          <p>Saved as {current.from_email}. Send a test email to check it works.</p>
        )}
      </div>

      <form
        onSubmit={handleSubmit((values) => {
          setFormError(null);
          setSaved(false);
          setTest(null);
          save.mutate(values);
        })}
        className="form-stagger grid gap-4"
        noValidate
      >
        {formError ? <FormMessage>{formError}</FormMessage> : null}
        {saved ? <FormMessage tone="success">Saved. Send a test email to check it works.</FormMessage> : null}

        <div className="flex flex-col gap-1.5">
          <label htmlFor="mail-provider" className="text-sm font-medium">Mail provider</label>
          <select id="mail-provider" className={input} {...register("provider")}>
            {Object.entries(providerNames).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>

        {provider === "custom" ? (
          <>
            <Field id="mail-host" label="Mail server" placeholder="smtp.yourcompany.com" error={errors.smtp_host?.message} {...register("smtp_host")} />
            <div className="grid grid-cols-2 gap-4">
              <Field id="mail-port" label="Port" inputMode="numeric" error={errors.smtp_port?.message} {...register("smtp_port")} />
              <div className="flex flex-col gap-1.5">
                <label htmlFor="mail-security" className="text-sm font-medium">Security</label>
                <select id="mail-security" className={input} {...register("smtp_security")}>
                  <option value="starttls">STARTTLS (port 587)</option>
                  <option value="ssl">SSL (port 465)</option>
                </select>
              </div>
            </div>
          </>
        ) : null}

        <Field
          id="mail-username"
          label={provider === "custom" ? "Login name" : "Email address"}
          type={provider === "custom" ? "text" : "email"}
          autoComplete="off"
          placeholder={provider === "custom" ? "" : "reception@yourclinic.com"}
          error={errors.username?.message}
          {...register("username")}
        />
        <Field
          id="mail-password"
          label={provider === "gmail" ? "App password" : "Password"}
          type="password"
          autoComplete="new-password"
          placeholder={current?.has_password ? "Saved. Leave blank to keep it." : ""}
          error={errors.password?.message}
          {...register("password")}
        />
        {provider === "gmail" ? (
          <p className="-mt-2 text-sm text-slate">
            Gmail will not accept your normal password. Turn on 2-step verification for the account, then create an{" "}
            <a className="underline" href="https://myaccount.google.com/apppasswords" target="_blank" rel="noreferrer">app password</a>{" "}
            (16 letters) and paste it here.
          </p>
        ) : null}
        {provider === "outlook" ? (
          <p className="-mt-2 text-sm text-slate">
            Your Microsoft 365 admin must allow &ldquo;authenticated SMTP&rdquo; for this mailbox. If sending fails, ask them.
          </p>
        ) : null}
        {provider === "custom" ? (
          <Field id="mail-from" label="Send emails from" type="email" placeholder="hello@yourclinic.com" error={errors.from_email?.message} {...register("from_email")} />
        ) : null}
        <Field id="mail-name" label="Sender name (optional)" placeholder="Bright Smile Dental" error={errors.from_name?.message} {...register("from_name")} />

        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving…" : "Save"}</Button>
          <Button
            type="button"
            variant="secondary"
            disabled={!current || isDirty || sendTest.isPending}
            title={!current ? "Save your details first" : isDirty ? "Save your changes first" : undefined}
            onClick={() => {
              setFormError(null);
              setTest(null);
              sendTest.mutate();
            }}
          >
            {sendTest.isPending ? "Sending…" : "Send test email"}
          </Button>
          {current ? (
            <Button type="button" variant="secondary" disabled={remove.isPending} onClick={() => remove.mutate()}>
              Stop using this account
            </Button>
          ) : null}
        </div>
        {test ? (
          test.ok ? (
            <FormMessage tone="success">Test email sent to {test.sent_to}. Check that inbox.</FormMessage>
          ) : (
            <FormMessage>{test.error}</FormMessage>
          )
        ) : null}
      </form>
    </div>
  );
}
