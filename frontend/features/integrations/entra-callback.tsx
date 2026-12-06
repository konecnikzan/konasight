"use client";

import { AlertTriangle, ArrowLeft, Loader2 } from "lucide-react";
import { useSearchParams } from "next/navigation";
import { useTranslations } from "next-intl";
import { useEffect, useRef, useState } from "react";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { PageHeader } from "@/components/shared/page-header";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { Link, useRouter } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/client";

import { useCompleteConnect, type CallbackParams } from "./api";

const KEYS = ["code", "tenant", "admin_consent", "error"] as const;

/** Reads only the parameters the backend expects; everything else Microsoft sends is dropped. */
export function readCallbackParams(search: URLSearchParams): CallbackParams | null {
  const state = search.get("state");
  if (!state) return null;
  const params: CallbackParams = { state };
  for (const key of KEYS) {
    const value = search.get(key);
    if (value) params[key] = value;
  }
  return params;
}

/**
 * Microsoft redirects here twice: after sign-in and after admin consent. The backend
 * decides what comes next; this page only relays the parameters once.
 */
export function EntraCallback() {
  const t = useTranslations("integrations.callback");
  const search = useSearchParams();
  const router = useRouter();
  const { organizationId } = useActiveOrganization();
  const complete = useCompleteConnect(organizationId);
  const errorMessage = useErrorMessage();
  const [params] = useState(() => readCallbackParams(new URLSearchParams(search.toString())));
  const sent = useRef(false);

  const submit = () => {
    if (!params) return;
    complete.mutate(params, {
      onSuccess: (result) => {
        if (result.next_url) {
          window.location.assign(result.next_url);
        } else {
          toast.success(t("connected"));
          router.replace("/integrations");
        }
      },
    });
  };

  useEffect(() => {
    // Strict Mode runs effects twice; the state value is single-use.
    if (sent.current) return;
    sent.current = true;
    submit();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const retryable = complete.error instanceof ApiError && complete.error.code === "consent_not_effective";
  const redirecting = complete.data?.next_url;

  return (
    <>
      <PageHeader title={t("title")} />
      {!params ? (
        <Problem message={t("missing")} />
      ) : complete.error ? (
        <Problem message={errorMessage(complete.error)} onRetry={retryable ? submit : undefined} />
      ) : (
        <p className="flex items-center gap-2 text-sm text-muted-foreground" role="status">
          <Loader2 className="size-4 animate-spin" aria-hidden />
          {redirecting ? t("redirecting") : t("working")}
        </p>
      )}
    </>
  );
}

function Problem({ message, onRetry }: { message: string; onRetry?: () => void }) {
  const t = useTranslations("integrations.callback");
  return (
    <div className="max-w-xl space-y-4">
      <Alert variant="destructive">
        <AlertTriangle aria-hidden />
        <AlertTitle>{t("failedTitle")}</AlertTitle>
        <AlertDescription>{message}</AlertDescription>
      </Alert>
      <div className="flex gap-2">
        {onRetry ? <Button onClick={onRetry}>{t("retry")}</Button> : null}
        <Button variant="outline" asChild>
          <Link href="/integrations">
            <ArrowLeft className="size-4" aria-hidden />
            {t("back")}
          </Link>
        </Button>
      </div>
    </div>
  );
}
