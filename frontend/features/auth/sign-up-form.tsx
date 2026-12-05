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
import { Link, useRouter } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";
import { localePath } from "@/i18n/routing";

import { AuthCard, FormError } from "./auth-card";
import { safeNext, useAuthErrorMessage } from "./auth-error";

export function SignUpForm() {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const authError = useAuthErrorMessage();
  const [error, setError] = useState<string | null>(null);

  const schema = z.object({
    name: z
      .string()
      .trim()
      .min(1, t("validation.required"))
      .max(200, t("validation.maxLength", { max: 200 })),
    email: z.email(t("validation.email")),
    password: z
      .string()
      .min(12, t("validation.minLength", { min: 12 }))
      .max(128, t("validation.maxLength", { max: 128 })),
  });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", email: "", password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    const { error } = await authClient.signUp.email({ ...values, callbackURL: localePath(locale, next) });
    if (error) {
      setError(authError(error));
      return;
    }
    router.push(`/verify-email?email=${encodeURIComponent(values.email)}`);
  });

  return (
    <AuthCard
      title={t("auth.signUp.title")}
      description={t("auth.signUp.subtitle")}
      footer={
        <span>
          {t("auth.signUp.haveAccount")}{" "}
          <Link href="/sign-in" className="font-medium text-foreground underline-offset-4 hover:underline">
            {t("auth.signUp.signInLink")}
          </Link>
        </span>
      }
    >
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <FormError message={error} />
        <FormField id="name" label={t("auth.signUp.name")} error={errors.name?.message}>
          <Input
            autoComplete="name"
            {...fieldA11y("name", errors.name?.message)}
            {...form.register("name")}
          />
        </FormField>
        <FormField id="email" label={t("auth.signUp.email")} error={errors.email?.message}>
          <Input
            type="email"
            autoComplete="email"
            {...fieldA11y("email", errors.email?.message)}
            {...form.register("email")}
          />
        </FormField>
        <FormField
          id="password"
          label={t("auth.signUp.password")}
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
          {isSubmitting ? t("common.loading") : t("auth.signUp.submit")}
        </Button>
      </form>
    </AuthCard>
  );
}
