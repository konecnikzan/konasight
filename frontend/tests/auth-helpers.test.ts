import { describe, expect, it } from "vitest";

import { safeNext } from "@/features/auth/auth-error";
import { localeFromUrl } from "@/lib/server/mailer";
import { localePath } from "@/i18n/routing";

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
  it("reads unprefixed default-locale URLs as English", () => {
    expect(localeFromUrl("http://localhost:3000/api/auth/verify-email?token=x&callbackURL=%2Foverview")).toBe("en");
    expect(localeFromUrl("http://localhost:3000/reset-password?token=x")).toBe("en");
  });

  it("falls back to English for unsupported locales", () => {
    expect(localeFromUrl("http://localhost:3000/api/auth/verify-email?callbackURL=%2Fde%2Fx")).toBe("en");
    expect(localeFromUrl("not a url")).toBe("en");
  });
});

describe("localePath", () => {
  it("leaves default-locale paths unprefixed", () => {
    expect(localePath("en", "/overview")).toBe("/overview");
    expect(localePath("en", "/invite/abc")).toBe("/invite/abc");
  });
});
