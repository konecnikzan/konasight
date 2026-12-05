import { getSessionCookie } from "better-auth/cookies";
import createMiddleware from "next-intl/middleware";
import { NextResponse, type NextRequest } from "next/server";

import { isAppLocale, localePath, routing, type AppLocale } from "./i18n/routing";

const handleI18nRouting = createMiddleware(routing);

/** Paths (after the locale prefix) reachable without a session. */
const PUBLIC_PATHS = [
  "/sign-in",
  "/sign-up",
  "/verify-email",
  "/forgot-password",
  "/reset-password",
  "/two-factor",
  "/invite",
];

function stripLocale(pathname: string): { locale: AppLocale; rest: string } {
  const [, maybeLocale, ...rest] = pathname.split("/");
  if (isAppLocale(maybeLocale)) {
    return { locale: maybeLocale, rest: `/${rest.join("/")}` };
  }
  return { locale: routing.defaultLocale, rest: pathname };
}

/**
 * Locale routing plus an *optimistic* auth redirect based on cookie presence.
 * This is UX only: every API call is authorized by the backend.
 */
export default function proxy(request: NextRequest) {
  const { locale, rest } = stripLocale(request.nextUrl.pathname);
  const isPublic = PUBLIC_PATHS.some((p) => rest === p || rest.startsWith(`${p}/`));

  if (!isPublic && !getSessionCookie(request)) {
    const signIn = new URL(localePath(locale, "/sign-in"), request.url);
    if (rest !== "/") signIn.searchParams.set("next", rest);
    return NextResponse.redirect(signIn);
  }
  return handleI18nRouting(request);
}

export const config = {
  matcher: "/((?!api|_next|_vercel|.*\\..*).*)",
};
