import { render, screen } from "@testing-library/react";
import { NextIntlClientProvider, useFormatter } from "next-intl";
import { afterEach, describe, expect, it, vi } from "vitest";

import { BrowserTimeZone } from "@/components/shared/browser-time-zone";
import en from "@/messages/en.json";

function Clock() {
  const format = useFormatter();
  return <p>{format.dateTime(new Date("2026-01-01T12:00:00Z"), { hour: "numeric", hourCycle: "h23" })}</p>;
}

describe("BrowserTimeZone", () => {
  afterEach(() => vi.restoreAllMocks());

  it("formats dates in the viewer's time zone, not the server's", () => {
    const resolved = Intl.DateTimeFormat().resolvedOptions();
    vi.spyOn(Intl.DateTimeFormat.prototype, "resolvedOptions").mockReturnValue({
      ...resolved,
      timeZone: "America/New_York",
    });
    render(
      <NextIntlClientProvider locale="en" messages={en} timeZone="UTC">
        <BrowserTimeZone>
          <Clock />
        </BrowserTimeZone>
      </NextIntlClientProvider>,
    );
    expect(screen.getByText("07")).toBeInTheDocument(); // 12:00 UTC is 07:00 in New York
  });
});
