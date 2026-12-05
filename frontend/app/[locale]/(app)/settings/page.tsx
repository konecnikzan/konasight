import { locale } from "next/root-params";

import { redirect } from "@/i18n/navigation";

export default async function SettingsIndex() {
  redirect({ href: "/settings/organization", locale: (await locale()) as "en" | "sl" });
}
