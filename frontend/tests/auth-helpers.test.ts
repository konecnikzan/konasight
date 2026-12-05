import { describe, expect, it } from "vitest";

import { safeNext } from "@/features/auth/auth-error";
import { localeFromUrl } from "@/lib/server/mailer";

describe("safeNext (open-redirect protection)", () => {
  it.each([
    ["/settings/members", "/settings/members"],
    ["/invite/abc", "/invite/abc"],
    [null, "/overview"],
    ["https://evil.example", "/overview"],
    ["//evil.example", "/overview"],
    ["/\\evil.example", "/overview"],
    ["javascript:alert(1)", "/overview"],
  ])("%s -> %s", (input, expected) => {
    expect(safeNext(input)).toBe(expected);
  });
});

describe("localeFromUrl", () => {
  it("uses the locale of the callback URL", () => {
    expect(localeFromUrl("http://localhost:3000/api/auth/verify-email?token=x&callbackURL=%2Fsl%2Foverview")).toBe("sl");
    expect(localeFromUrl("http://localhost:3000/sl/reset-password?token=x")).toBe("sl");
  });

  it("falls back to English", () => {
    expect(localeFromUrl("http://localhost:3000/api/auth/verify-email?callbackURL=%2Fde%2Fx")).toBe("en");
    expect(localeFromUrl("not a url")).toBe("en");
  });
});
