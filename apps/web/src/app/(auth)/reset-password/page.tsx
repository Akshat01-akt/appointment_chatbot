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

const schema = z.object({ new_password: z.string().min(12, "Use at least 12 characters.") });
type Values = z.infer<typeof schema>;

function ResetForm() {
  const router = useRouter();
  const token = useSearchParams().get("token");
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  if (!token) {
    return (
      <FormMessage>
        This reset link is incomplete. <Link href="/forgot-password" className="underline">Request a new one</Link>.
      </FormMessage>
    );
  }

  async function onSubmit(values: Values) {
    setFormError(null);
    try {
      await api("/auth/reset-password", { body: { token, ...values } });
      router.push("/login");
    } catch (error) {
      setFormError(applyApiError(error, setError));
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
      {formError ? (
        <FormMessage>
          {formError} <Link href="/forgot-password" className="underline">Request a new link</Link>.
        </FormMessage>
      ) : null}
      <Field id="new_password" label="New password" type="password" autoComplete="new-password" error={errors.new_password?.message} {...register("new_password")} />
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Saving…" : "Set new password"}
      </Button>
    </form>
  );
}

export default function ResetPasswordPage() {
  return (
    <AuthShell title="Choose a new password" subtitle="You'll be logged out everywhere else once it's changed.">
      <Suspense>
        <ResetForm />
      </Suspense>
    </AuthShell>
  );
}
