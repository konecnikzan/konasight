"use client";

import { CheckCircle2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { Button } from "@/components/ui/button";
import { FullPageSpinner } from "@/components/shared/states";
import { AuthCard, FormError } from "@/features/auth/auth-card";
import { useErrorMessage } from "@/hooks/use-error-message";
import { Link, useRouter } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";

import { useAcceptInvitation } from "./api";

export function AcceptInvitation() {
  const t = useTranslations();
  const router = useRouter();
  const { token } = useParams<{ token: string }>();
  const session = authClient.useSession();
  const accept = useAcceptInvitation();
  const errorMessage = useErrorMessage();
  const attempted = useRef(false);

  useEffect(() => {
    if (session.data && !attempted.current) {
      attempted.current = true;
      accept.mutate(token);
    }
  }, [session.data, token, accept]);

  if (session.isPending) return <FullPageSpinner />;

  const next = encodeURIComponent(`/invite/${token}`);

  if (!session.data) {
    return (
      <AuthCard title={t("invite.title")} description={t("invite.signInToAccept")}>
        <div className="flex gap-2">
          <Button asChild className="flex-1">
            <Link href={`/sign-in?next=${next}`}>{t("invite.signIn")}</Link>
          </Button>
          <Button asChild variant="outline" className="flex-1">
            <Link href={`/sign-up?next=${next}`}>{t("invite.signUp")}</Link>
          </Button>
        </div>
      </AuthCard>
    );
  }

  return (
    <AuthCard title={t("invite.title")}>
      {accept.isPending || accept.isIdle ? (
        <p className="text-sm text-muted-foreground" role="status">{t("invite.accepting")}</p>
      ) : accept.isError ? (
        <FormError message={errorMessage(accept.error)} />
      ) : (
        <div className="space-y-4">
          <p className="flex items-start gap-2 text-sm" role="status">
            <CheckCircle2 className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
            {t("invite.accepted", {
              organization: accept.data.organization_name,
              role: t(`roles.${accept.data.role}`),
            })}
          </p>
          <Button
            className="w-full"
            onClick={() => {
              window.localStorage.setItem("konasight.activeOrganization", accept.data.organization_id);
              router.replace("/overview");
            }}
          >
            {t("invite.goToOrganization")}
          </Button>
        </div>
      )}
    </AuthCard>
  );
}
