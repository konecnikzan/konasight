"use client";

import { useLocale, useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Separator } from "@/components/ui/separator";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { LocaleSwitcher } from "@/components/shared/locale-switcher";
import { PageHeader } from "@/components/shared/page-header";
import { useUpdateMe } from "@/features/organizations/api";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { hasMultipleLocales } from "@/i18n/routing";
import type { Locale } from "@/lib/api/types";

import { TwoFactorSettings } from "./two-factor-settings";

export function ProfileSettings() {
  const t = useTranslations();
  const locale = useLocale() as Locale;
  const { me } = useActiveOrganization();
  const update = useUpdateMe();
  const errorMessage = useErrorMessage();
  const [name, setName] = useState(me.display_name ?? "");
  const [validation, setValidation] = useState<string | undefined>();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setValidation(t("validation.required"));
    if (trimmed.length > 200) return setValidation(t("validation.maxLength", { max: 200 }));
    setValidation(undefined);
    update.mutate(
      { display_name: trimmed },
      { onSuccess: () => toast.success(t("common.saved")), onError: (e) => toast.error(errorMessage(e)) },
    );
  };

  return (
    <>
      <PageHeader title={t("settings.profile.title")} description={t("settings.profile.description")} />
      <div className="space-y-6">
        <Card>
          <CardContent>
            <form onSubmit={submit} noValidate className="max-w-md space-y-4">
              <FormField id="profile-name" label={t("settings.profile.name")} error={validation}>
                <Input
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  autoComplete="name"
                  {...fieldA11y("profile-name", validation)}
                />
              </FormField>
              <FormField id="profile-email" label={t("settings.profile.email")}>
                <Input id="profile-email" value={me.email} readOnly disabled />
              </FormField>
              <Button type="submit" disabled={update.isPending || name.trim() === (me.display_name ?? "")}>
                {update.isPending ? t("common.saving") : t("common.save")}
              </Button>
            </form>
            {hasMultipleLocales ? (
              <>
                <Separator className="my-6" />
                <div className="space-y-1.5">
                  <p className="text-sm font-medium">{t("settings.profile.language")}</p>
                  <p className="text-sm text-muted-foreground">{t("settings.profile.languageHint")}</p>
                  <LocaleSwitcher
                    onChange={(next) => {
                      if (next !== locale) update.mutate({ locale: next });
                    }}
                  />
                </div>
              </>
            ) : null}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-base">{t("settings.profile.security")}</CardTitle>
            <CardDescription className="sr-only">
              {t("settings.profile.twoFactorDescription")}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <TwoFactorSettings />
          </CardContent>
        </Card>
      </div>
    </>
  );
}
