import { defineRouting } from "next-intl/routing";

/**
 * Supported languages: the single source of truth for the frontend.
 * Adding one: append it here, add `messages/<locale>.json` (the catalog test enforces
 * identical keys) and register it in `lib/server/mailer.ts`. See README, "Adding a language".
 */
export const routing = defineRouting({
  locales: ["en"],
  defaultLocale: "en",
  // The default language has no URL prefix (/overview); others would (/de/overview).
  localePrefix: "as-needed",
});

export type AppLocale = (typeof routing.locales)[number];

export const hasMultipleLocales = (routing.locales as readonly string[]).length > 1;

export function isAppLocale(value: string | undefined): value is AppLocale {
  return (routing.locales as readonly string[]).includes(value ?? "");
}

/** URL path for `locale`, honouring the prefix mode (plain strings; usable in proxy and emails). */
export function localePath(locale: AppLocale, path: string): string {
  return locale === routing.defaultLocale ? path : `/${locale}${path}`;
}
