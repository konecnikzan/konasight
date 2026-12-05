"use client";

import { useLocale, useTranslations } from "next-intl";
import { Suspense, useTransition } from "react";

import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { usePathname, useRouter } from "@/i18n/navigation";
import { hasMultipleLocales, routing, type AppLocale } from "@/i18n/routing";

type Props = { onChange?: (locale: AppLocale) => void };

/** Suspense-wrapped: the current pathname is runtime data on dynamic routes. */
export function LocaleSwitcher(props: Props) {
  if (!hasMultipleLocales) return null;
  return (
    <Suspense fallback={<div className="h-8 w-36" aria-hidden />}>
      <LocaleSelect {...props} />
    </Suspense>
  );
}

function LocaleSelect({ onChange }: Props) {
  const t = useTranslations();
  const locale = useLocale();
  const router = useRouter();
  const pathname = usePathname();
  const [isPending, startTransition] = useTransition();

  return (
    <Select
      value={locale}
      disabled={isPending}
      onValueChange={(next) => {
        const target = next as AppLocale;
        onChange?.(target);
        startTransition(() => router.replace(pathname, { locale: target }));
      }}
    >
      <SelectTrigger size="sm" className="w-36" aria-label={t("nav.language")}>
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
  );
}
