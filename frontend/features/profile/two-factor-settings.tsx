"use client";

import QRCode from "qrcode";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { FormField } from "@/components/shared/form-field";
import { FormError } from "@/features/auth/auth-card";
import { useAuthErrorMessage } from "@/features/auth/auth-error";
import { authClient } from "@/lib/auth-client";

type Step = "closed" | "password" | "scan" | "backup";

export function TwoFactorSettings() {
  const t = useTranslations();
  const authError = useAuthErrorMessage();
  const session = authClient.useSession();
  const enabled = Boolean(session.data?.user.twoFactorEnabled);

  const [step, setStep] = useState<Step>("closed");
  const [password, setPassword] = useState("");
  const [code, setCode] = useState("");
  const [qr, setQr] = useState<string | null>(null);
  const [backupCodes, setBackupCodes] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  const close = () => {
    setStep("closed");
    setPassword("");
    setCode("");
    setQr(null);
    setError(null);
  };

  const submitPassword = async (event: FormEvent) => {
    event.preventDefault();
    setPending(true);
    setError(null);
    if (enabled) {
      const { error } = await authClient.twoFactor.disable({ password });
      setPending(false);
      if (error) return setError(authError(error));
      toast.success(t("settings.profile.twoFactorDisabled"));
      await session.refetch();
      return close();
    }
    const { data, error } = await authClient.twoFactor.enable({ password, method: "totp" });
    setPending(false);
    if (error || !data || data.method !== "totp") return setError(authError(error));
    // Rendered locally: the URI contains the TOTP secret and must not leave the browser.
    setQr(await QRCode.toDataURL(data.totpURI, { margin: 1, width: 192 }));
    setBackupCodes(data.backupCodes);
    setStep("scan");
  };

  const submitCode = async (event: FormEvent) => {
    event.preventDefault();
    setPending(true);
    setError(null);
    const { error } = await authClient.twoFactor.verifyTotp({ code: code.trim() });
    setPending(false);
    if (error) return setError(authError(error));
    toast.success(t("settings.profile.twoFactorEnabled"));
    setStep("backup");
  };

  return (
    <div className="flex flex-wrap items-center justify-between gap-4">
      <div className="space-y-1">
        <div className="flex items-center gap-2">
          <p className="text-sm font-medium">{t("settings.profile.twoFactorTitle")}</p>
          <Badge variant={enabled ? "default" : "outline"}>
            {enabled ? t("settings.profile.twoFactorOn") : t("settings.profile.twoFactorOff")}
          </Badge>
        </div>
        <p className="text-sm text-muted-foreground">{t("settings.profile.twoFactorDescription")}</p>
      </div>
      <Button variant={enabled ? "outline" : "default"} size="sm" onClick={() => setStep("password")} disabled={session.isPending}>
        {enabled ? t("settings.profile.disable") : t("settings.profile.enable")}
      </Button>

      <Dialog open={step !== "closed"} onOpenChange={(open) => (open ? null : step === "backup" ? (void session.refetch(), close()) : close())}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("settings.profile.twoFactorTitle")}</DialogTitle>
            {step === "scan" ? <DialogDescription>{t("settings.profile.scanQr")}</DialogDescription> : null}
            {step === "backup" ? <DialogDescription>{t("settings.profile.backupCodesHint")}</DialogDescription> : null}
          </DialogHeader>
          <FormError message={error} />

          {step === "password" ? (
            <form onSubmit={submitPassword} className="space-y-4">
              <FormField id="2fa-password" label={t("settings.profile.confirmPassword")}>
                <Input id="2fa-password" type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} autoFocus required />
              </FormField>
              <Button type="submit" className="w-full" disabled={pending || !password}>
                {t("common.continue")}
              </Button>
            </form>
          ) : null}

          {step === "scan" ? (
            <form onSubmit={submitCode} className="space-y-4">
              {qr ? (
                // eslint-disable-next-line @next/next/no-img-element -- local data URL
                <img src={qr} alt="" width={192} height={192} className="mx-auto rounded-md border" />
              ) : null}
              <FormField id="2fa-code" label={t("auth.twoFactor.code")}>
                <Input id="2fa-code" inputMode="numeric" autoComplete="one-time-code" value={code} onChange={(e) => setCode(e.target.value)} required />
              </FormField>
              <Button type="submit" className="w-full" disabled={pending || code.trim().length < 6}>
                {t("settings.profile.verify")}
              </Button>
            </form>
          ) : null}

          {step === "backup" ? (
            <div className="space-y-4">
              <ul className="grid grid-cols-2 gap-2 rounded-md bg-muted p-3 font-mono text-sm">
                {backupCodes.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
              <Button
                className="w-full"
                onClick={() => {
                  void session.refetch();
                  close();
                }}
              >
                {t("settings.profile.done")}
              </Button>
            </div>
          ) : null}
        </DialogContent>
      </Dialog>
    </div>
  );
}
