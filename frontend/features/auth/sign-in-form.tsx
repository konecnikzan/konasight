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

export type SocialProvider = "microsoft" | "google";

export function SignInForm({ providers }: { providers: SocialProvider[] }) {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const next = safeNext(useSearchParams().get("next"));
  const authError = useAuthErrorMessage();
  const [error, setError] = useState<string | null>(null);

  const schema = z.object({
    email: z.email(t("validation.email")),
    password: z.string().min(1, t("validation.required")),
  });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", password: "" },
  });
  const { errors, isSubmitting } = form.formState;

  const onSubmit = form.handleSubmit(async (values) => {
    setError(null);
    const { data, error } = await authClient.signIn.email({
      ...values,
      callbackURL: localePath(locale, next),
    });
    if (error) {
      if (error.code === "EMAIL_NOT_VERIFIED") {
        router.push(`/verify-email?email=${encodeURIComponent(values.email)}`);
        return;
      }
      setError(authError(error));
      return;
    }
    // With 2FA enabled the client plugin redirects to the challenge page.
    if (data && !("twoFactorRedirect" in data && data.twoFactorRedirect)) router.replace(next);
  });

  return (
    <AuthCard
      title={t("auth.signIn.title")}
      description={t("auth.signIn.subtitle")}
      footer={
        <span>
          {t("auth.signIn.noAccount")}{" "}
          <Link href="/sign-up" className="font-medium text-foreground underline-offset-4 hover:underline">
            {t("auth.signIn.signUpLink")}
          </Link>
        </span>
      }
    >
      <div className="space-y-4">
        {providers.length > 0 ? (
          <>
            <div className="grid gap-2">
              {providers.map((provider) => (
                <Button
                  key={provider}
                  type="button"
                  variant="outline"
                  onClick={() =>
                    void authClient.signIn.social({ provider, callbackURL: localePath(locale, next) })
                  }
                >
                  {provider === "microsoft" ? t("auth.signIn.withMicrosoft") : t("auth.signIn.withGoogle")}
                </Button>
              ))}
            </div>
            <div className="flex items-center gap-3 text-xs text-muted-foreground">
              <span className="h-px flex-1 bg-border" />
              {t("auth.signIn.or")}
              <span className="h-px flex-1 bg-border" />
            </div>
          </>
        ) : null}
        <form onSubmit={onSubmit} className="space-y-4" noValidate>
          <FormError message={error} />
          <FormField id="email" label={t("auth.signIn.email")} error={errors.email?.message}>
            <Input
              type="email"
              autoComplete="email"
              {...fieldA11y("email", errors.email?.message)}
              {...form.register("email")}
            />
          </FormField>
          <FormField id="password" label={t("auth.signIn.password")} error={errors.password?.message}>
            <Input
              type="password"
              autoComplete="current-password"
              {...fieldA11y("password", errors.password?.message)}
              {...form.register("password")}
            />
          </FormField>
          <div className="flex justify-end">
            <Link href="/forgot-password" className="text-xs text-muted-foreground hover:text-foreground">
              {t("auth.signIn.forgot")}
            </Link>
          </div>
          <Button type="submit" className="w-full" disabled={isSubmitting}>
            {isSubmitting ? t("common.loading") : t("auth.signIn.submit")}
          </Button>
        </form>
      </div>
    </AuthCard>
  );
}
