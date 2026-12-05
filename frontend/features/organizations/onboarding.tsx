"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useLocale, useTranslations } from "next-intl";
import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { FullPageSpinner } from "@/components/shared/states";
import { AuthCard, FormError } from "@/features/auth/auth-card";
import { useErrorMessage } from "@/hooks/use-error-message";
import { useRouter } from "@/i18n/navigation";
import { hasMultipleLocales, routing } from "@/i18n/routing";
import { authClient } from "@/lib/auth-client";
import type { Locale } from "@/lib/api/types";

import { useCreateOrganization } from "./api";

export function Onboarding() {
  const t = useTranslations();
  const locale = useLocale() as Locale;
  const router = useRouter();
  const session = authClient.useSession();
  const create = useCreateOrganization();
  const errorMessage = useErrorMessage();

  const schema = z.object({
    name: z
      .string()
      .trim()
      .min(2, t("validation.minLength", { min: 2 }))
      .max(200, t("validation.maxLength", { max: 200 })),
    default_locale: z.enum(routing.locales),
  });
  const form = useForm<z.infer<typeof schema>>({
    resolver: zodResolver(schema),
    defaultValues: { name: "", default_locale: locale },
  });
  const { errors } = form.formState;

  useEffect(() => {
    if (!session.isPending && !session.data) router.replace("/sign-in?next=/onboarding");
  }, [session.isPending, session.data, router]);

  if (session.isPending || !session.data) return <FullPageSpinner />;

  const onSubmit = form.handleSubmit((values) =>
    create.mutate(values, {
      onSuccess: (org) => {
        window.localStorage.setItem("konasight.activeOrganization", org.id);
        router.replace("/overview");
      },
    }),
  );

  return (
    <AuthCard title={t("onboarding.title")} description={t("onboarding.subtitle")}>
      <form onSubmit={onSubmit} className="space-y-4" noValidate>
        <FormError message={create.error ? errorMessage(create.error) : null} />
        <FormField id="name" label={t("onboarding.name")} error={errors.name?.message}>
          <Input
            placeholder={t("onboarding.namePlaceholder")}
            autoComplete="organization"
            {...fieldA11y("name", errors.name?.message)}
            {...form.register("name")}
          />
        </FormField>
        {/* Shown only when there is a choice of language. */}
        {hasMultipleLocales ? (
          <FormField
            id="default_locale"
            label={t("onboarding.defaultLocale")}
            hint={t("onboarding.defaultLocaleHint")}
          >
            <Controller
              control={form.control}
              name="default_locale"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger
                    id="default_locale"
                    className="w-full"
                    aria-describedby="default_locale-hint"
                  >
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    {routing.locales.map((l) => (
                      <SelectItem key={l} value={l}>
                        {t(`locales.${l}`)}
                      </SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </FormField>
        ) : null}
        <Button type="submit" className="w-full" disabled={create.isPending}>
          {create.isPending ? t("common.saving") : t("onboarding.submit")}
        </Button>
        <p className="text-xs text-muted-foreground">{t("onboarding.invitedHint")}</p>
      </form>
    </AuthCard>
  );
}
