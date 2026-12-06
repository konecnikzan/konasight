"use client";

import { AlertTriangle, Check, Loader2, RefreshCw, Unplug, X } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { toast } from "sonner";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { PageHeader } from "@/components/shared/page-header";
import { ErrorState, TableSkeleton } from "@/components/shared/states";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import type { ConnectionStatus, Integration, SyncRun } from "@/lib/api/types";

import { useDisconnect, useIntegrations, useRequestSync, useStartConnect, useSyncRuns } from "./api";

const STATUS_VARIANT: Record<ConnectionStatus, "default" | "secondary" | "destructive" | "outline"> = {
  not_connected: "outline",
  pending: "secondary",
  connected: "default",
  error: "destructive",
  disconnected: "outline",
};

const READS = ["applications", "assignments", "permissions"] as const;
const NOT_READS = ["content", "signIns", "userConsent"] as const;

export function IntegrationsPage() {
  const t = useTranslations("integrations");
  const { organization, organizationId } = useActiveOrganization();
  const integrations = useIntegrations(organizationId);
  const entra = integrations.data?.find((i) => i.provider === "microsoft_entra");

  return (
    <>
      <PageHeader title={t("title")} description={t("description", { organization: organization?.name ?? "" })} />
      {integrations.isLoading ? (
        <TableSkeleton rows={4} />
      ) : integrations.error || !entra ? (
        <ErrorState error={integrations.error} onRetry={() => void integrations.refetch()} />
      ) : (
        <EntraCard integration={entra} />
      )}
    </>
  );
}

export function EntraCard({ integration }: { integration: Integration }) {
  const t = useTranslations("integrations.entra");
  const { can } = useActiveOrganization();
  const canManage = can("integrations:manage");
  const active = integration.status === "connected" || integration.status === "error";

  return (
    <Card>
      <CardHeader>
        <div className="flex flex-wrap items-center gap-2">
          <CardTitle className="text-base">{t("name")}</CardTitle>
          <Badge variant={STATUS_VARIANT[integration.status]}>{t(`status.${integration.status}`)}</Badge>
        </div>
        <CardDescription>{t("summary")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-6">
        {!integration.configured ? (
          <Alert>
            <AlertTriangle aria-hidden />
            <AlertDescription>{t("notConfigured")}</AlertDescription>
          </Alert>
        ) : null}
        {active ? <ConnectedDetails integration={integration} canManage={canManage} /> : <Explanation integration={integration} />}
      </CardContent>
      {canManage && integration.configured && !active ? (
        <CardFooter>
          <ConnectButton reconnect={integration.status === "disconnected"} />
        </CardFooter>
      ) : null}
    </Card>
  );
}

function Explanation({ integration }: { integration: Integration }) {
  const t = useTranslations("integrations.entra");
  const reads = READS.map((key) => t(`reads.${key}`));
  const notReads = NOT_READS.map((key) => t(`notReads.${key}`));
  return (
    <div className="space-y-4 text-sm">
      <div className="grid gap-4 sm:grid-cols-2">
        <section>
          <h3 className="mb-2 font-medium">{t("readsTitle")}</h3>
          <ul className="space-y-1.5">
            {reads.map((item) => (
              <li key={item} className="flex gap-2">
                <Check className="mt-0.5 size-4 shrink-0 text-brand" aria-hidden />
                {item}
              </li>
            ))}
          </ul>
        </section>
        <section>
          <h3 className="mb-2 font-medium">{t("notReadsTitle")}</h3>
          <ul className="space-y-1.5">
            {notReads.map((item) => (
              <li key={item} className="flex gap-2">
                <X className="mt-0.5 size-4 shrink-0 text-muted-foreground" aria-hidden />
                {item}
              </li>
            ))}
          </ul>
        </section>
      </div>
      <p className="text-muted-foreground">{t("storageNote")}</p>
      <p className="text-muted-foreground">{t("evidenceNote")}</p>
      <p>
        {t("permissionLabel")}{" "}
        {integration.permissions.map((p) => (
          <code key={p} className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs">
            {p}
          </code>
        ))}
      </p>
      <p className="text-muted-foreground">{t("consentNote")}</p>
    </div>
  );
}

function ConnectButton({ reconnect }: { reconnect: boolean }) {
  const t = useTranslations("integrations.entra");
  const start = useStartConnect();
  const errorMessage = useErrorMessage();
  const connect = () =>
    start.mutate(undefined, {
      onSuccess: ({ url }) => window.location.assign(url),
      onError: (e) => toast.error(errorMessage(e)),
    });
  // Stay disabled after success: the browser is leaving for Microsoft.
  const busy = start.isPending || start.isSuccess;
  return (
    <Button onClick={connect} disabled={busy}>
      {busy ? <Loader2 className="size-4 animate-spin" aria-hidden /> : null}
      {busy ? t("connecting") : reconnect ? t("reconnect") : t("connect")}
    </Button>
  );
}

function ConnectedDetails({ integration, canManage }: { integration: Integration; canManage: boolean }) {
  const t = useTranslations("integrations");
  const format = useFormatter();
  const { organizationId } = useActiveOrganization();
  const sync = useRequestSync(organizationId);
  const disconnect = useDisconnect(organizationId);
  const errorMessage = useErrorMessage();
  const run = integration.latest_run;
  const running = run?.status === "queued" || run?.status === "running";
  const date = (value: string | null) => (value ? format.dateTime(new Date(value), "long") : t("entra.never"));

  const requestSync = () =>
    sync.mutate(undefined, {
      onSuccess: () => toast.success(t("entra.syncQueued")),
      onError: (e) => toast.error(errorMessage(e)),
    });
  const confirmDisconnect = () =>
    disconnect.mutate(undefined, {
      onSuccess: () => toast.success(t("entra.disconnected")),
      onError: (e) => toast.error(errorMessage(e)),
    });

  return (
    <div className="space-y-6">
      {integration.status === "error" && integration.last_error_code ? (
        <Alert variant="destructive">
          <AlertTriangle aria-hidden />
          <AlertTitle>{t("entra.errorTitle")}</AlertTitle>
          <AlertDescription>
            <SyncErrorText code={integration.last_error_code} />
          </AlertDescription>
        </Alert>
      ) : null}

      <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[12rem_1fr]">
        <dt className="text-muted-foreground">{t("entra.tenant")}</dt>
        <dd className="font-mono text-xs break-all">{integration.tenant_id}</dd>
        <dt className="text-muted-foreground">{t("entra.lastSync")}</dt>
        <dd>{date(integration.last_sync_at)}</dd>
        <dt className="text-muted-foreground">{t("entra.lastSuccess")}</dt>
        <dd>{date(integration.last_success_at)}</dd>
      </dl>
      {integration.connected_at ? (
        <p className="text-xs text-muted-foreground">
          {t("entra.connectedBy", {
            name: integration.connected_by?.display_name ?? integration.connected_by?.email ?? "—",
            date: format.dateTime(new Date(integration.connected_at), "long"),
          })}{" "}
          · {t("entra.schedule")}
        </p>
      ) : null}

      {canManage ? (
        <div className="flex flex-wrap gap-2">
          <Button onClick={requestSync} disabled={running || sync.isPending}>
            {running ? <Loader2 className="size-4 animate-spin" aria-hidden /> : <RefreshCw className="size-4" aria-hidden />}
            {running ? t("entra.syncing") : t("entra.syncNow")}
          </Button>
          <ConfirmDialog
            trigger={
              <Button variant="outline" disabled={disconnect.isPending}>
                <Unplug className="size-4" aria-hidden />
                {t("entra.disconnect")}
              </Button>
            }
            title={t("entra.disconnectTitle")}
            description={t("entra.disconnectBody")}
            confirmLabel={t("entra.disconnect")}
            onConfirm={confirmDisconnect}
          />
        </div>
      ) : null}

      <SyncHistory poll={running} />
    </div>
  );
}

export function SyncErrorText({ code }: { code: string }) {
  const t = useTranslations("integrations.syncError");
  const key = code as Parameters<typeof t>[0];
  return <>{t.has(key) ? t(key) : t("unknown", { code })}</>;
}

function SyncHistory({ poll }: { poll: boolean }) {
  const t = useTranslations("integrations");
  const { organizationId } = useActiveOrganization();
  const runs = useSyncRuns(organizationId, true, poll);

  return (
    <section className="space-y-3">
      <h3 className="text-sm font-medium">{t("entra.historyTitle")}</h3>
      {runs.isLoading ? (
        <TableSkeleton rows={3} />
      ) : runs.error ? (
        <ErrorState error={runs.error} onRetry={() => void runs.refetch()} />
      ) : !runs.data?.length ? (
        <p className="text-sm text-muted-foreground">{t("entra.historyEmpty")}</p>
      ) : (
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("run.columnStarted")}</TableHead>
                <TableHead>{t("run.columnTrigger")}</TableHead>
                <TableHead>{t("run.columnStatus")}</TableHead>
                <TableHead>{t("run.columnResult")}</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {runs.data.map((run) => (
                <RunRow key={run.id} run={run} />
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  );
}

function RunRow({ run }: { run: SyncRun }) {
  const t = useTranslations("integrations.run");
  const format = useFormatter();
  return (
    <TableRow>
      <TableCell className="text-sm tabular-nums">
        {format.dateTime(new Date(run.started_at ?? run.created_at), "short")}
      </TableCell>
      <TableCell className="text-sm text-muted-foreground">{t(`trigger.${run.trigger}`)}</TableCell>
      <TableCell>
        <Badge variant={run.status === "failed" ? "destructive" : run.status === "succeeded" ? "secondary" : "outline"}>
          {t(`status.${run.status}`)}
        </Badge>
      </TableCell>
      <TableCell className="text-sm text-muted-foreground">
        {run.status === "succeeded" ? (
          t("stats", {
            scanned: run.stats.applications_scanned ?? 0,
            ai: run.stats.ai_applications ?? 0,
            review: run.stats.pending_review ?? 0,
          })
        ) : run.error_code ? (
          <SyncErrorText code={run.error_code} />
        ) : (
          "—"
        )}
      </TableCell>
    </TableRow>
  );
}
