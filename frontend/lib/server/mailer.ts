import nodemailer from "nodemailer";
import { createTranslator } from "next-intl";

import { routing, type AppLocale } from "../../i18n/routing";
import en from "../../messages/en.json";
import { serverEnv } from "./env";

// One entry per supported language (see i18n/routing.ts).
const catalogs: Record<AppLocale, typeof en> = { en };

type AuthEmail = "verifyEmail" | "resetPassword";

/**
 * Auth emails are localised from the locale prefix of the callback URL that the
 * client passed (e.g. `/de/overview`), falling back to the default locale.
 */
export function localeFromUrl(url: string): AppLocale {
  try {
    const callback = new URL(url).searchParams.get("callbackURL") ?? new URL(url).pathname;
    const candidate = callback.split("/")[1];
    return routing.locales.find((l) => l === candidate) ?? routing.defaultLocale;
  } catch {
    return routing.defaultLocale;
  }
}

export async function sendAuthEmail(kind: AuthEmail, to: string, url: string): Promise<void> {
  const env = serverEnv();
  const locale = localeFromUrl(url);
  const t = createTranslator({ locale, messages: catalogs[locale], namespace: "emails" });

  const transport = nodemailer.createTransport({
    host: env.SMTP_HOST,
    port: env.SMTP_PORT,
    secure: false,
    requireTLS: env.SMTP_STARTTLS,
    auth:
      env.SMTP_USERNAME && env.SMTP_PASSWORD
        ? { user: env.SMTP_USERNAME, pass: env.SMTP_PASSWORD }
        : undefined,
  });

  try {
    await transport.sendMail({
      from: env.EMAIL_FROM,
      to,
      subject: t(`${kind}.subject`),
      text: `${t(`${kind}.body`)}\n\n${url}\n\n${t("footer")}`,
    });
  } catch (error) {
    // Never log the URL: it contains a single-use token.
    console.error("auth_email_failed", { kind, error: (error as Error).name });
  }
}
