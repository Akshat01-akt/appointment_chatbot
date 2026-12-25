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
  organization_name: z.string().optional(), // required unless joining via invitation
  full_name: z.string().min(1, "Enter your name."),
  email: z.email("Enter a valid email address."),
  password: z.string().min(12, "Use at least 12 characters."),
});
type Values = z.infer<typeof schema>;

function RegisterForm() {
  const router = useRouter();
  // Invited people arrive with ?next=/accept-invitation... and join an existing organization.
  const requested = useSearchParams().get("next");
  const next = requested ? safeNext(requested, "") || null : null;
  const invited = next?.startsWith("/accept-invitation") ?? false;
  const queryClient = useQueryClient();
  const [formError, setFormError] = useState<string | null>(null);
  const [showPassword, setShowPassword] = useState(false);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({ resolver: zodResolver(schema) });

  async function onSubmit(values: Values) {
    setFormError(null);
    if (!invited && (values.organization_name ?? "").trim().length < 2) {
      setError("organization_name", { message: "Enter your business name." });
      return;
    }
    try {
      const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
      await api("/auth/register", {
        body: { ...values, organization_name: invited ? undefined : values.organization_name, timezone },
      });
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      router.push(next ?? "/dashboard");
    } catch (error) {
      setFormError(applyApiError(error, setError, { email_taken: "email" }, Object.keys(schema.shape)));
    }
  }

  return (
    <>
      <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
        {formError ? <FormMessage>{formError}</FormMessage> : null}
        {invited ? null : (
          <Field id="organization_name" label="Business name" autoComplete="organization" error={errors.organization_name?.message} {...register("organization_name")} />
        )}
        <Field id="full_name" label="Your name" autoComplete="name" error={errors.full_name?.message} {...register("full_name")} />
        <Field id="email" label="Work email" type="email" autoComplete="email" error={errors.email?.message} {...register("email")} />
        <div className="flex flex-col gap-1.5">
          <Field id="password" label="Password" type={showPassword ? "text" : "password"} autoComplete="new-password" placeholder="At least 12 characters" error={errors.password?.message} {...register("password")} />
          <label className="flex items-center gap-2 text-sm text-slate">
            <input type="checkbox" checked={showPassword} onChange={(e) => setShowPassword(e.target.checked)} />
            Show what I type
          </label>
        </div>
        <Button type="submit" disabled={isSubmitting}>
          {isSubmitting ? "Creating account…" : "Create account"}
        </Button>
      </form>
      <p className="mt-6 text-sm text-slate">
        Already have an account?{" "}
        <Link href={next ? `/login?next=${encodeURIComponent(next)}` : "/login"} className="font-semibold text-ink underline">
          Log in
        </Link>
      </p>
    </>
  );
}

export default function RegisterPage() {
  return (
    <AuthShell title="Create your receptionist" subtitle="Start with your business details. You can change everything later.">
      <Suspense>
        <RegisterForm />
      </Suspense>
    </AuthShell>
  );
}
