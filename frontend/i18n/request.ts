import { hasLocale } from "next-intl";
import { getRequestConfig } from "next-intl/server";
import * as rootParams from "next/root-params";
import { notFound } from "next/navigation";

import { formats } from "./formats";
import { routing } from "./routing";

export default getRequestConfig(async ({ locale }) => {
  if (!locale) {
    const param = await rootParams.locale();
    if (!hasLocale(routing.locales, param)) notFound();
    locale = param;
  }
  return {
    locale,
    formats,
    // Server-rendered output uses UTC; the client switches to the viewer's zone (BrowserTimeZone).
    timeZone: "UTC",
    messages: (await import(`../messages/${locale}.json`)).default,
  };
});
