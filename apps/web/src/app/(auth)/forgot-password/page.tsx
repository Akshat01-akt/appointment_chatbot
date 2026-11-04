"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { AuthShell, FormMessage } from "@/components/auth-shell";
import { Button } from "@/components/ui/button";
import { Field } from "@/components/ui/field";
import { api } from "@/lib/api";
import { applyApiError } from "@/lib/form-errors";

const schema = z.object({ email: z.email("Enter a valid email address.") });
type Values = z.infer<typeof schema>;

export default function ForgotPasswordPage() {
  const router = useRouter();
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  async function onSubmit(values: Values) {
    setFormError(null);
    try {
      await api("/auth/forgot-password", { body: values });
      router.push(`/reset-password?email=${encodeURIComponent(values.email)}`);
    } catch (error) {
      setFormError(applyApiError(error, setError));
    }
  }

  return (
    <AuthShell title="Reset your password" subtitle="Enter your email and we'll send you a 6-digit code.">
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        {formError ? <FormMessage>{formError}</FormMessage> : null}
        <Field id="email" label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Sending…" : "Send code"}
        </Button>
      </form>
      <p className="mt-6 text-sm">
        <Link href="/login" className="font-semibold underline">
          Back to log in
        </Link>
      </p>
    </AuthShell>
  );
}
