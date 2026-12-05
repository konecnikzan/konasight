"use client";

import { MailCheck } from "lucide-react";
import { useLocale, useTranslations } from "next-intl";
import { useSearchParams } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import { Link } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";
import { localePath } from "@/i18n/routing";

import { AuthCard } from "./auth-card";
import { useAuthErrorMessage } from "./auth-error";

export function VerifyEmail() {
  const t = useTranslations("auth.verifyEmail");
  const locale = useLocale();
  const email = useSearchParams().get("email");
  const authError = useAuthErrorMessage();
  const [sending, setSending] = useState(false);

  const resend = async () => {
    if (!email) return;
    setSending(true);
    const { error } = await authClient.sendVerificationEmail({
      email,
      callbackURL: localePath(locale, "/overview"),
    });
    setSending(false);
    if (error) toast.error(authError(error));
    else toast.success(t("resent"));
  };

  return (
    <AuthCard title={t("title")}>
      <div className="space-y-4 text-sm">
        <div className="flex size-10 items-center justify-center rounded-full bg-brand-subtle">
          <MailCheck className="size-5 text-brand" aria-hidden />
        </div>
        <p className="text-muted-foreground">{email ? t("body", { email }) : t("bodyNoEmail")}</p>
        <div className="flex flex-wrap gap-2">
          {email ? (
            <Button variant="outline" onClick={() => void resend()} disabled={sending}>
              {t("resend")}
            </Button>
          ) : null}
          <Button variant="ghost" asChild>
            <Link href="/sign-in">{t("backToSignIn")}</Link>
          </Button>
        </div>
      </div>
    </AuthCard>
  );
}
