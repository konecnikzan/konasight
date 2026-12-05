"use client";

import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { FormField } from "@/components/shared/form-field";
import { useRouter } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";

import { AuthCard, FormError } from "./auth-card";
import { useAuthErrorMessage } from "./auth-error";

export function TwoFactorChallenge() {
  const t = useTranslations("auth.twoFactor");
  const router = useRouter();
  const authError = useAuthErrorMessage();
  const [mode, setMode] = useState<"totp" | "backup">("totp");
  const [code, setCode] = useState("");
  const [trustDevice, setTrustDevice] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const submit = async (event: FormEvent) => {
    event.preventDefault();
    setPending(true);
    setError(null);
    const { error } =
      mode === "totp"
        ? await authClient.twoFactor.verifyTotp({ code: code.trim(), trustDevice })
        : await authClient.twoFactor.verifyBackupCode({ code: code.trim(), trustDevice });
    setPending(false);
    if (error) setError(authError(error));
    else router.replace("/overview");
  };

  return (
    <AuthCard title={t("title")} description={mode === "totp" ? t("subtitle") : undefined}>
      <form onSubmit={submit} className="space-y-4">
        <FormError message={error} />
        <FormField id="code" label={mode === "totp" ? t("code") : t("backupCode")}>
          <Input
            id="code"
            value={code}
            onChange={(e) => setCode(e.target.value)}
            autoComplete="one-time-code"
            inputMode={mode === "totp" ? "numeric" : "text"}
            autoFocus
            required
          />
        </FormField>
        <label className="flex items-center gap-2 text-sm">
          <input
            type="checkbox"
            className="size-4 accent-[var(--primary)]"
            checked={trustDevice}
            onChange={(e) => setTrustDevice(e.target.checked)}
          />
          {t("trustDevice")}
        </label>
        <Button type="submit" className="w-full" disabled={pending || !code.trim()}>
          {t("submit")}
        </Button>
        <button
          type="button"
          className="w-full text-center text-xs text-muted-foreground hover:text-foreground"
          onClick={() => {
            setMode(mode === "totp" ? "backup" : "totp");
            setCode("");
            setError(null);
          }}
        >
          {mode === "totp" ? t("useBackupCode") : t("useAuthenticator")}
        </button>
      </form>
    </AuthCard>
  );
}
