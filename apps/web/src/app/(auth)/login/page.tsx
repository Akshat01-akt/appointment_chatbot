"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useQueryClient } from "@tanstack/react-query";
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
import { safeNext } from "@/lib/safe-redirect";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  password: z.string().min(1, "Enter your password."),
});
type Values = z.infer<typeof schema>;

function LoginForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const next = safeNext(useSearchParams().get("next"));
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
      await api("/auth/login", { body: values });
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      router.push(next);
    } catch (error) {
      setFormError(applyApiError(error, setError));
    }
  }

  return (
    <>
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        {formError ? <FormMessage>{formError}</FormMessage> : null}
        <Field id="email" label="Email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
        <Field id="password" label="Password" type="password" autoComplete="current-password" error={errors.password?.message} {...register("password")} />
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Logging in…" : "Log in"}
        </Button>
      </form>
      <p className="mt-4 text-sm">
        <Link href="/forgot-password" className="text-slate underline">
          Forgot your password?
        </Link>
      </p>
      <p className="mt-6 text-sm text-slate">
        New here?{" "}
        <Link href={next === "/dashboard" ? "/register" : `/register?next=${encodeURIComponent(next)}`} className="font-semibold text-ink underline">
          Create an account
        </Link>
      </p>
    </>
  );
}

export default function LoginPage() {
  return (
    <AuthShell title="Log in" subtitle="Welcome back. Manage your receptionist and bookings.">
      <Suspense>
        <LoginForm />
      </Suspense>
    </AuthShell>
  );
}
