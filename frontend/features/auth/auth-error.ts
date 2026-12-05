"use client";

import { useTranslations } from "next-intl";

interface BetterAuthError {
  status?: number;
  code?: string;
}

/** Maps Better Auth client errors to translated, non-revealing messages. */
export function useAuthErrorMessage() {
  const t = useTranslations("auth.errors");
  return (error: BetterAuthError | null | undefined): string => {
    if (!error) return t("generic");
    if (error.status === 429) return t("tooManyRequests");
    switch (error.code) {
      case "INVALID_EMAIL_OR_PASSWORD":
        return t("invalidCredentials");
      case "EMAIL_NOT_VERIFIED":
        return t("emailNotVerified");
      case "USER_ALREADY_EXISTS":
      case "USER_ALREADY_EXISTS_USE_ANOTHER_EMAIL":
        return t("userExists");
      case "INVALID_CODE":
      case "INVALID_TWO_FACTOR_AUTHENTICATION":
      case "INVALID_BACKUP_CODE":
      case "INVALID_TOKEN":
        return t("invalidCode");
      default:
        return t("generic");
    }
  };
}

/** Only allow same-app relative redirect targets (prevents open redirects). */
export function safeNext(next: string | null, fallback = "/overview"): string {
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.includes("\\")) return fallback;
  return next;
}
