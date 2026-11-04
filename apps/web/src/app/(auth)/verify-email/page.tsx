"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQueryClient } from "@tanstack/react-query";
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
import { useMe } from "@/lib/queries";

const schema = z.object({
  email: z.email("Enter a valid email address."),
  code: z.string().regex(/^\d{6}$/, "Enter the 6-digit code."),
});
type Values = z.infer<typeof schema>;

function CodeForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const me = useMe();
  const signedInEmail = me.data?.user.email;
  const fromLink = useSearchParams().get("email") ?? "";
  const [formError, setFormError] = useState<string | null>(null);
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm<Values>({
    resolver: zodResolver(schema),
    values: { email: signedInEmail ?? fromLink, code: "" },
  });
  const resend = useMutation({ mutationFn: () => api("/auth/resend-verification", { method: "POST" }) });

  async function onSubmit(values: Values) {
    setFormError(null);
    try {
      await api("/auth/verify-email", { body: values });
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      router.push("/dashboard");
    } catch (error) {
      setFormError(applyApiError(error, setError, { invalid_code: "code", too_many_attempts: "code" }));
    }
  }

  return (
    <form onSubmit={handleSubmit(onSubmit)} className="flex flex-col gap-4" noValidate>
      {formError ? <FormMessage>{formError}</FormMessage> : null}
      <Field id="email" label="Email" type="email" autoComplete="email" readOnly={Boolean(signedInEmail)} error={errors.email?.message} {...register("email")} />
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
      <Button type="submit" disabled={isSubmitting}>
        {isSubmitting ? "Verifying…" : "Verify email"}
      </Button>
      {signedInEmail ? (
        resend.isSuccess ? (
          <FormMessage tone="success">A new code is on its way.</FormMessage>
        ) : (
          <Button type="button" variant="secondary" disabled={resend.isPending} onClick={() => resend.mutate()}>
            {resend.isPending ? "Sending…" : "Send a new code"}
          </Button>
        )
      ) : (
        <p className="text-sm text-slate">
          Need a new code? <Link href="/login?next=/verify-email" className="font-semibold underline">Log in</Link> and ask for one.
        </p>
      )}
    </form>
  );
}

export default function VerifyEmailPage() {
  return (
    <AuthShell title="Verify your email" subtitle="Enter the 6-digit code we emailed you.">
      <Suspense>
        <CodeForm />
      </Suspense>
    </AuthShell>
  );
}
