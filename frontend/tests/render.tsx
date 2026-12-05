import { render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactElement } from "react";

import { formats } from "@/i18n/formats";
import en from "@/messages/en.json";
import sl from "@/messages/sl.json";

export function renderWithIntl(ui: ReactElement, locale: "en" | "sl" = "en") {
  return render(
    <NextIntlClientProvider locale={locale} messages={locale === "en" ? en : sl} formats={formats} timeZone="Europe/Ljubljana">
      {ui}
    </NextIntlClientProvider>,
  );
}
