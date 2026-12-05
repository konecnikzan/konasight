import type { Metadata } from "next";
import { NextIntlClientProvider } from "next-intl";
import { getTranslations } from "next-intl/server";
import { Geist, Geist_Mono } from "next/font/google";
import { locale } from "next/root-params";

import { Providers } from "@/components/providers";
import { BrowserTimeZone } from "@/components/shared/browser-time-zone";
import { routing } from "@/i18n/routing";

import "../globals.css";

const geistSans = Geist({ variable: "--font-geist-sans", subsets: ["latin", "latin-ext"] });
const geistMono = Geist_Mono({ variable: "--font-geist-mono", subsets: ["latin"] });

export function generateStaticParams() {
  return routing.locales.map((l) => ({ locale: l }));
}

export async function generateMetadata(): Promise<Metadata> {
  const t = await getTranslations("common");
  return { title: { default: t("appName"), template: `%s · ${t("appName")}` }, description: t("tagline") };
}

export default async function LocaleLayout({ children }: LayoutProps<"/[locale]">) {
  return (
    <html lang={await locale()} className={`${geistSans.variable} ${geistMono.variable}`}>
      <body className="min-h-svh">
        <NextIntlClientProvider>
          <BrowserTimeZone>
            <Providers>{children}</Providers>
          </BrowserTimeZone>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}
