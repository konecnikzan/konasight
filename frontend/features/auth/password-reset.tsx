"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { Link } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";
import { localePath } from "@/i18n/routing";

import { AuthCard, FormError } from "./auth-card";
import { useAuthErrorMessage } from "./auth-error";

export function ForgotPasswordForm() {
  const t = useTranslations();
  const locale = useLocale();
  const [sent, setSent] = useState(false);
  const schema = z.object({ email: z.email(t("validation.email")) });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async ({ email }) => {
    // Always report success so the form does not reveal which accounts exist.
    await authClient.requestPasswordReset({ email, redirectTo: localePath(locale, "/reset-password") });
    setSent(true);
  });

  return (
    <AuthCard title={t("auth.forgotPassword.title")} description={t("auth.forgotPassword.subtitle")}>
      {sent ? (
        <p className="text-sm text-muted-foreground" role="status">
          {t("auth.forgotPassword.sent")}
        </p>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <FormField id="email" label={t("auth.signIn.email")} error={errors.email?.message}>
            <Input
              type="email"
              autoComplete="email"
              {...fieldA11y("email", errors.email?.message)}
              {...form.register("email")}
            />
          </FormField>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {t("auth.forgotPassword.submit")}
          </Button>
        </form>
      )}
      <div className="mt-4 text-center">
        <Link href="/sign-in" className="text-xs text-muted-foreground hover:text-foreground">
          {t("auth.verifyEmail.backToSignIn")}
        </Link>
      </div>
    </AuthCard>
  );
}

export function ResetPasswordForm() {
  const t = useTranslations();
  const token = useSearchParams().get("token");
  const authError = useAuthErrorMessage();
  const [error, setError] = useState<string | null>(null);
  const [done, setDone] = useState(false);
  const schema = z.object({
    password: z
      .string()
      .min(12, t("validation.minLength", { min: 12 }))
      .max(128, t("validation.maxLength", { max: 128 })),
  });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async ({ password }) => {
    if (!token) return;
    setError(null);
    const { error } = await authClient.resetPassword({ newPassword: password, token });
    if (error)
      setError(error.code === "INVALID_TOKEN" ? t("auth.resetPassword.invalidLink") : authError(error));
    else setDone(true);
  });

  return (
    <AuthCard title={t("auth.resetPassword.title")}>
      {!token ? (
        <FormError message={t("auth.resetPassword.invalidLink")} />
      ) : done ? (
        <div className="space-y-4">
          <p className="text-sm text-muted-foreground" role="status">
            {t("auth.resetPassword.done")}
          </p>
          <Button asChild className="w-full">
            <Link href="/sign-in">{t("auth.signIn.submit")}</Link>
          </Button>
        </div>
      ) : (
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <FormError message={error} />
          <FormField
            id="password"
            label={t("auth.resetPassword.password")}
            hint={t("auth.signUp.passwordHint")}
            error={errors.password?.message}
          >
            <Input
              type="password"
              autoComplete="new-password"
              {...fieldA11y("password", errors.password?.message, t("auth.signUp.passwordHint"))}
              {...form.register("password")}
            />
          </FormField>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {t("auth.resetPassword.submit")}
          </Button>
        </form>
      )}
    </AuthCard>
  );
}
