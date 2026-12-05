import { render } from "@testing-library/react";
import { NextIntlClientProvider } from "next-intl";
import type { ReactElement } from "react";

import { formats } from "@/i18n/formats";
import en from "@/messages/en.json";

export function renderWithIntl(ui: ReactElement, { timeZone = "UTC" }: { timeZone?: string } = {}) {
  return render(
    <NextIntlClientProvider locale="en" messages={en} formats={formats} timeZone={timeZone}>
      {ui}
    </NextIntlClientProvider>,
  );
}
