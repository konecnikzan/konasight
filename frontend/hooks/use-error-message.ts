"use client";

import { useTranslations } from "next-intl";

import { ApiError } from "@/lib/api/client";

/** Maps API error codes to translated messages, with a generic fallback. */
export function useErrorMessage() {
  const t = useTranslations("errors");
  return (error: unknown): string => {
    if (error instanceof ApiError) {
      const key = error.code as Parameters<typeof t>[0];
      if (t.has(key)) return t(key);
    }
    return t("generic");
  };
}
