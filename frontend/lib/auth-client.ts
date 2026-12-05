"use client";

import { jwtClient, twoFactorClient } from "better-auth/client/plugins";
import { createAuthClient } from "better-auth/react";

export const authClient = createAuthClient({
  plugins: [
    jwtClient(),
    twoFactorClient({
      onTwoFactorRedirect() {
        const locale = window.location.pathname.split("/")[1] || "en";
        // Called by the auth client outside the React tree, so no router is available.
        // eslint-disable-next-line @next/next/no-location-assign-relative-destination
        window.location.href = `/${locale}/two-factor`;
      },
    }),
  ],
});
