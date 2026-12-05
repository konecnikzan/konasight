"use client";

import { jwtClient, twoFactorClient } from "better-auth/client/plugins";
import { createAuthClient } from "better-auth/react";

import { isAppLocale, localePath, routing } from "@/i18n/routing";

export const authClient = createAuthClient({
  plugins: [
    jwtClient(),
    twoFactorClient({
      onTwoFactorRedirect() {
        const segment = window.location.pathname.split("/")[1];
        const locale = isAppLocale(segment) ? segment : routing.defaultLocale;
        // Called by the auth client outside the React tree, so no router is available.
        window.location.href = localePath(locale, "/two-factor");
      },
    }),
  ],
});
