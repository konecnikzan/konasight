"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { useTranslations } from "next-intl";
import { useEffect } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, TableSkeleton } from "@/components/shared/states";
import { useErrorMessage } from "@/hooks/use-error-message";
import { hasMultipleLocales, routing } from "@/i18n/routing";

import { useActiveOrganization } from "./active-organization";
import { useUpdateOrganization } from "./api";

export function OrganizationSettings() {
  const t = useTranslations();
  const { organization, organizationId, isLoading, error, can } = useActiveOrganization();
  const update = useUpdateOrganization(organizationId);
  const errorMessage = useErrorMessage();
  const editable = can("org:update");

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
    defaultValues: { name: "", default_locale: "en" },
  });

  useEffect(() => {
    if (organization) form.reset({ name: organization.name, default_locale: organization.default_locale });
  }, [organization, form]);

  const header = (
    <PageHeader
      title={t("settings.organization.title")}
      description={t("settings.organization.description")}
    />
  );
  if (isLoading)
    return (
      <>
        {header}
        <TableSkeleton rows={3} />
      </>
    );
  if (error || !organization)
    return (
      <>
        {header}
        <ErrorState error={error} />
      </>
    );

  const { errors, isDirty } = form.formState;
  const onSubmit = form.handleSubmit((values) =>
    update.mutate(values, {
      onSuccess: () => toast.success(t("common.saved")),
      onError: (e) => toast.error(errorMessage(e)),
    }),
  );

  return (
    <>
      {header}
      <Card>
        <form onSubmit={onSubmit} noValidate>
          <CardContent className="max-w-md space-y-4">
            <FormField id="org-name" label={t("settings.organization.name")} error={errors.name?.message}>
              <Input
                disabled={!editable}
                {...fieldA11y("org-name", errors.name?.message)}
                {...form.register("name")}
              />
            </FormField>
            <FormField id="org-slug" label={t("settings.organization.slug")}>
              <Input
                id="org-slug"
                value={organization.slug}
                readOnly
                disabled
                className="font-mono text-xs"
              />
            </FormField>
            {/* Shown only when there is a choice of language. */}
            {hasMultipleLocales ? (
              <FormField
                id="org-locale"
                label={t("settings.organization.defaultLocale")}
                hint={t("settings.organization.defaultLocaleHint")}
              >
                <Controller
                  control={form.control}
                  name="default_locale"
                  render={({ field }) => (
                    <Select value={field.value} onValueChange={field.onChange} disabled={!editable}>
                      <SelectTrigger id="org-locale" className="w-full" aria-describedby="org-locale-hint">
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
          </CardContent>
          <CardFooter className="mt-6 justify-between border-t pt-6">
            <p className="text-xs text-muted-foreground">
              {editable ? null : t("settings.organization.readOnly")}
            </p>
            {editable ? (
              <Button type="submit" disabled={!isDirty || update.isPending}>
                {update.isPending ? t("common.saving") : t("common.save")}
              </Button>
            ) : null}
          </CardFooter>
        </form>
      </Card>
    </>
  );
}
