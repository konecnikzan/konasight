"use client";

import { NextIntlClientProvider, useLocale, useMessages } from "next-intl";
import { useSyncExternalStore, type ReactNode } from "react";

import { formats } from "@/i18n/formats";

const subscribe = () => () => {};
const browserTimeZone = () => Intl.DateTimeFormat().resolvedOptions().timeZone;
const serverTimeZone = () => "UTC";

/**
 * Formats dates in the viewer's own time zone. The server renders with UTC; after
 * hydration the browser's IANA zone takes over, so there is no hydration mismatch.
 */
export function BrowserTimeZone({ children }: { children: ReactNode }) {
  const locale = useLocale();
  const messages = useMessages();
  const timeZone = useSyncExternalStore(subscribe, browserTimeZone, serverTimeZone);
  return (
    <NextIntlClientProvider locale={locale} messages={messages} formats={formats} timeZone={timeZone}>
      {children}
    </NextIntlClientProvider>
  );
}
