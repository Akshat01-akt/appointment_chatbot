"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";

import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { ApiError } from "@/lib/api";
import { patientApi, patientKeys } from "@/lib/patient-api";

const RESEND_SECONDS = 60;

/** Email one-time code sign-in: ask for a code, type it, done. The same card is used on the booking
 *  page and on My appointments. */
export function CodeSignIn({
  slug,
  email,
  onEmailChange,
  intro,
}: {
  slug: string;
  email: string;
  onEmailChange: (email: string) => void;
  intro?: string;
}) {
  const queryClient = useQueryClient();
  const [sent, setSent] = useState(false);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [wait, setWait] = useState(0);

  useEffect(() => {
    if (wait <= 0) return;
    const t = setTimeout(() => setWait((w) => w - 1), 1000);
    return () => clearTimeout(t);
  }, [wait]);

  async function sendCode() {
    setError(null);
    setBusy(true);
    try {
      await patientApi(slug).requestCode(email.trim());
      setSent(true);
      setCode("");
      setWait(RESEND_SECONDS);
    } catch (e) {
      if (e instanceof ApiError && e.code === "code_recently_sent") {
        setSent(true);
        setError("A code was sent a moment ago. Check your email, then enter it below.");
      } else if (e instanceof ApiError && e.status === 429) {
        setError("Too many requests. Wait a minute and try again.");
      } else if (e instanceof ApiError && e.status === 422) {
        setError("Enter a valid email address.");
      } else {
        setError("We couldn't send the code. Check your connection and try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  async function verify() {
    setError(null);
    setBusy(true);
    try {
      await patientApi(slug).verifyCode(email.trim(), code);
      await queryClient.invalidateQueries({ queryKey: patientKeys.me(slug) });
      await queryClient.invalidateQueries({ queryKey: patientKeys.appointments(slug) });
    } catch (e) {
      if (e instanceof ApiError && e.code === "too_many_attempts") {
        setSent(false);
        setError("Too many wrong tries. Ask for a new code.");
      } else if (e instanceof ApiError && e.status === 400) {
        setError("That code is wrong or has expired. Check the email, or ask for a new code.");
      } else {
        setError("We couldn't check the code. Try again.");
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-xl border border-line bg-bg/60 p-4">
      <p className="text-sm text-slate">{intro ?? "We email you a 6-digit code to confirm it's you. No password needed."}</p>
      <div className="mt-3 space-y-3">
        <Field
          id="patient-email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          disabled={sent}
          onChange={(e) => onEmailChange(e.target.value)}
          placeholder="you@example.com"
        />
        {sent ? (
          <>
            <Field
              id="patient-code"
              label="6-digit code"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              value={code}
              onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))}
              placeholder="123456"
              autoFocus
            />
            <div className="flex flex-wrap items-center gap-3">
              <Button type="button" disabled={busy || code.length !== 6} onClick={verify}>
                {busy ? "Checking…" : "Verify code"}
              </Button>
              <button
                type="button"
                disabled={wait > 0 || busy}
                onClick={sendCode}
                className="text-sm font-medium text-booked disabled:text-slate"
              >
                {wait > 0 ? `Send again in ${wait}s` : "Send a new code"}
              </button>
              <button type="button" onClick={() => setSent(false)} className="text-sm text-slate underline">
                Use a different email
              </button>
            </div>
          </>
        ) : (
          <Button type="button" disabled={busy || !email.includes("@")} onClick={sendCode}>
            {busy ? "Sending…" : "Email me a code"}
          </Button>
        )}
        {error ? (
          <p role="alert" className="rounded-md bg-danger/10 px-3 py-2 text-sm text-danger">
            {error}
          </p>
        ) : null}
      </div>
    </div>
  );
}
