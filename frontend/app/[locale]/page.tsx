import { locale } from "next/root-params";

import { redirect } from "@/i18n/navigation";

export default async function LocaleRoot() {
  redirect({ href: "/overview", locale: (await locale()) as "en" | "sl" });
}
