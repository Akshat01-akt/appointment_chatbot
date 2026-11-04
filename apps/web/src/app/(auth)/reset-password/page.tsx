"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AuthShell, FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  code: z.string().regex(/^\d{6}$/, "Enter the 6-digit code."),
  new_password: z.string().min(12, "Use at least 12 characters."),
});
type Values = z.infer<typeof schema>;

function ResetForm() {
  const router = useRouter();
  const email = useSearchParams().get("email") ?? "";
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema), values: { email, code: "", new_password: "" } });

  async function onSubmit(values: Values) {
    setFormError(null);
    try {
      await api("/auth/reset-password", { body: values });
      router.push("/login");
    } catch (error) {
      setFormError(applyApiError(error, setError, { invalid_code: "code", too_many_attempts: "code" }));
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
      {email ? (
        <FormMessage tone="success">If an account exists for {email}, a 6-digit code is on its way.</FormMessage>
      ) : null}
      {formError ? (
        <FormMessage>
          {formError} <Link href="/forgot-password" className="underline">Ask for a new code</Link>.
        </FormMessage>
      ) : null}
      <Field id="email" label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
      <Field
        id="code"
        label="6-digit code"
        inputMode="numeric"
        autoComplete="one-time-code"
        maxLength={6}
        placeholder="123456"
        error={errors.code?.message}
        {...register("code")}
      />
      <Field id="new_password" label="New password" type="password" autoComplete="new-password" error={errors.new_password?.message} {...register("new_password")} />
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving…" : "Set new password"}
      </Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthShell title="Choose a new password" subtitle="Enter the code we emailed you. You'll be logged out everywhere else once it's changed.">
      <Suspense>
        <ResetForm />
      </Suspense>
    </AuthShell>
  );
}
