import { locale } from "next/root-params";

import { redirect } from "@/i18n/navigation";
import type { AppLocale } from "@/i18n/routing";

export default async function SettingsIndex() {
  redirect({ href: "/settings/organization", locale: (await locale()) as AppLocale });
}
