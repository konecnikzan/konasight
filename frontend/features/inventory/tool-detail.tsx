"use client";

import { Archive, ArchiveRestore, ArrowLeft, Info, Pencil, Plus, X } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useState, type FormEvent, type ReactNode } from "react";
import { toast } from "sonner";

import { Alert, AlertDescription } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { ErrorState, TableSkeleton } from "@/components/shared/states";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { Link } from "@/i18n/navigation";
import type { AiTool, AiToolAlias, Observation } from "@/lib/api/types";

import { useAddAlias, useAiTool, useObservations, useRemoveAlias, useSetArchived } from "./api";
import { ApprovalBadge } from "./approval-badge";
import { ToolFormDialog } from "./tool-form-dialog";

export function ToolDetail({ toolId }: { toolId: string }) {
  const t = useTranslations("inventory.detail");
  const { organizationId } = useActiveOrganization();
  const tool = useAiTool(organizationId, toolId);

  return (
    <div className="space-y-6">
      <Link
        href="/inventory"
        className="inline-flex items-center gap-1 text-sm text-muted-foreground hover:text-foreground"
      >
        <ArrowLeft className="size-3.5" aria-hidden />
        {t("back")}
      </Link>
      {tool.isLoading ? (
        <TableSkeleton rows={6} />
      ) : tool.error || !tool.data ? (
        <ErrorState error={tool.error} onRetry={() => void tool.refetch()} />
      ) : (
        <ToolView tool={tool.data} />
      )}
    </div>
  );
}

function ToolView({ tool }: { tool: AiTool }) {
  const t = useTranslations("inventory");
  const { organizationId, can } = useActiveOrganization();
  const setArchived = useSetArchived(organizationId, tool.id);
  const errorMessage = useErrorMessage();
  const archived = tool.archived_at !== null;
  const canManage = can("inventory:manage");

  const toggleArchive = () =>
    setArchived.mutate(!archived, {
      onSuccess: () => toast.success(archived ? t("detail.restored") : t("detail.archived")),
      onError: (e) => toast.error(errorMessage(e)),
    });

  return (
    <>
      <div className="flex flex-wrap items-start justify-between gap-4">
        <div className="min-w-0 space-y-1.5">
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="text-xl font-semibold tracking-tight">{tool.name}</h1>
            <ApprovalBadge status={tool.approval_status} />
          </div>
          <p className="text-sm text-muted-foreground">
            {[tool.vendor, t(`category.${tool.category}`)].filter(Boolean).join(" · ")}
          </p>
        </div>
        {canManage ? (
          <div className="flex gap-2">
            {archived ? (
              <Button variant="outline" onClick={toggleArchive} disabled={setArchived.isPending}>
                <ArchiveRestore className="size-4" aria-hidden />
                {t("detail.restore")}
              </Button>
            ) : (
              <>
                <ConfirmDialog
                  trigger={
                    <Button variant="outline">
                      <Archive className="size-4" aria-hidden />
                      {t("detail.archive")}
                    </Button>
                  }
                  title={t("detail.archiveTitle", { name: tool.name })}
                  description={t("detail.archiveBody")}
                  confirmLabel={t("detail.archive")}
                  onConfirm={toggleArchive}
                />
                <ToolFormDialog
                  tool={tool}
                  trigger={
                    <Button>
                      <Pencil className="size-4" aria-hidden />
                      {t("detail.edit")}
                    </Button>
                  }
                />
              </>
            )}
          </div>
        ) : null}
      </div>

      {archived ? (
        <Alert>
          <Info aria-hidden />
          <AlertDescription>{t("detail.archivedBanner")}</AlertDescription>
        </Alert>
      ) : null}

      <div className="grid gap-6 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div className="space-y-6">
          <DetailsCard tool={tool} />
          <EvidenceCard toolId={tool.id} />
        </div>
        <div className="space-y-6">
          <Card>
            <CardHeader>
              <CardTitle className="text-base">{t("detail.usageTitle")}</CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm text-muted-foreground">{t("detail.usageUnavailable")}</p>
            </CardContent>
          </Card>
          <IdentifiersCard tool={tool} editable={canManage && !archived} />
        </div>
      </div>
    </>
  );
}

function DetailsCard({ tool }: { tool: AiTool }) {
  const t = useTranslations("inventory");
  const format = useFormatter();
  const date = (value: string | null) => (value ? format.dateTime(new Date(value), "long") : null);

  const rows: [string, ReactNode][] = [
    [t("form.toolType"), t(`toolType.${tool.tool_type}`)],
    [
      t("form.website"),
      tool.website ? (
        <a href={tool.website} target="_blank" rel="noopener noreferrer" className="break-all hover:underline">
          {tool.website}
        </a>
      ) : null,
    ],
    [t("form.department"), tool.department?.name],
    [t("form.owner"), tool.owner ? (tool.owner.display_name ?? tool.owner.email) : null],
    [t("form.businessPurpose"), tool.business_purpose],
    [t("form.description"), tool.description],
    [t("form.notes"), tool.notes],
    [t("detail.firstObserved"), date(tool.first_observed_at)],
    [t("detail.lastObserved"), date(tool.last_observed_at)],
  ];

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{t("detail.details")}</CardTitle>
      </CardHeader>
      <CardContent>
        <dl className="grid gap-x-6 gap-y-3 text-sm sm:grid-cols-[10rem_1fr]">
          {rows.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="whitespace-pre-line">
                {value || <span className="text-muted-foreground">{t("detail.notSet")}</span>}
              </dd>
            </div>
          ))}
        </dl>
      </CardContent>
    </Card>
  );
}

function EvidenceCard({ toolId }: { toolId: string }) {
  const t = useTranslations("inventory");
  const format = useFormatter();
  const { organizationId } = useActiveOrganization();
  const observations = useObservations(organizationId, toolId);

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{t("detail.evidenceTitle")}</CardTitle>
        <CardDescription>{t("detail.evidenceBody")}</CardDescription>
      </CardHeader>
      <CardContent>
        {observations.isLoading ? (
          <TableSkeleton rows={2} />
        ) : observations.error ? (
          <ErrorState error={observations.error} onRetry={() => void observations.refetch()} />
        ) : !observations.data?.items.length ? (
          <p className="text-sm text-muted-foreground">{t("detail.evidenceEmpty")}</p>
        ) : (
          <ol className="space-y-4">
            {observations.data.items.map((o) => (
              <li key={o.id} className="border-l-2 pl-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-sm font-medium">{t(`observationType.${o.observation_type}`)}</span>
                  <Badge variant="outline">{t(`source.${o.source}`)}</Badge>
                  <Badge variant="outline">{t(`confidence.${o.confidence}`)}</Badge>
                </div>
                <p className="mt-1 text-xs text-muted-foreground">{t(`observationTypeHint.${o.observation_type}`)}</p>
                {o.source === "microsoft_entra" ? <EntraEvidence observation={o} /> : null}
                <p className="mt-1 text-xs text-muted-foreground tabular-nums">
                  {format.dateTime(new Date(o.observed_at), "long")}
                  {o.recorded_by
                    ? ` · ${t("detail.recordedBy", { name: o.recorded_by.display_name ?? o.recorded_by.email })}`
                    : ""}
                </p>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

/** Integration evidence as recorded: what the source reported, never usage. */
function EntraEvidence({ observation }: { observation: Observation }) {
  const t = useTranslations("inventory.detail.evidence");
  const e = observation.evidence;
  const str = (key: string) => (typeof e[key] === "string" ? (e[key] as string) : null);
  const num = (key: string) => (typeof e[key] === "number" ? (e[key] as number) : 0);
  const permissions = Array.isArray(e.application_permissions) ? (e.application_permissions as string[]) : [];
  const lines: string[] = [];
  const name = str("application");
  if (name) {
    const publisher = str("publisher");
    lines.push(publisher ? `${t("application", { name })} ${t("publisher", { publisher })}` : t("application", { name }));
  }
  if (observation.observation_type === "application_discovered" && e.enabled === false) lines.push(t("disabled"));
  if (observation.observation_type === "application_assigned") {
    const values = { users: num("assigned_users"), groups: num("assigned_groups") };
    lines.push(e.assignments_truncated ? t("assignedAtLeast", values) : t("assigned", values));
    if (e.assignment_required === false) lines.push(t("assignmentOptional"));
  }
  if (permissions.length) lines.push(t("permissions", { permissions: permissions.join(", ") }));
  if (!lines.length) return null;
  return (
    <ul className="mt-1 space-y-0.5 text-xs">
      {lines.map((line) => (
        <li key={line}>{line}</li>
      ))}
    </ul>
  );
}

function IdentifiersCard({ tool, editable }: { tool: AiTool; editable: boolean }) {
  const t = useTranslations("inventory.detail");
  const { organizationId } = useActiveOrganization();
  const add = useAddAlias(organizationId, tool.id);
  const remove = useRemoveAlias(organizationId, tool.id);
  const errorMessage = useErrorMessage();
  const [kind, setKind] = useState<AiToolAlias["kind"]>("domain");
  const [value, setValue] = useState("");

  const submit = (event: FormEvent) => {
    event.preventDefault();
    if (!value.trim()) return;
    add.mutate(
      { kind, value: value.trim() },
      {
        onSuccess: () => {
          setValue("");
          toast.success(t("identifierAdded"));
        },
        onError: (e) => toast.error(errorMessage(e)),
      },
    );
  };

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-base">{t("identifiersTitle")}</CardTitle>
        <CardDescription>{t("identifiersBody")}</CardDescription>
      </CardHeader>
      <CardContent className="space-y-4">
        <ul className="divide-y rounded-md border">
          {tool.aliases.map((alias) => (
            <li key={alias.id} className="flex items-center justify-between gap-3 px-3 py-2">
              <div className="min-w-0">
                <p className="truncate font-mono text-xs">{alias.kind === "domain" ? alias.value : alias.display_value}</p>
                <p className="text-xs text-muted-foreground">
                  {t(`kind.${alias.kind}`)} · {t(`aliasSource.${alias.source}`)}
                </p>
              </div>
              {editable && alias.source !== "tool" ? (
                <Button
                  variant="ghost"
                  size="icon"
                  className="size-7"
                  aria-label={t("removeIdentifier", { value: alias.display_value })}
                  disabled={remove.isPending}
                  onClick={() =>
                    remove.mutate(alias.id, {
                      onSuccess: () => toast.success(t("identifierRemoved")),
                      onError: (e) => toast.error(errorMessage(e)),
                    })
                  }
                >
                  <X className="size-3.5" aria-hidden />
                </Button>
              ) : null}
            </li>
          ))}
        </ul>
        {editable ? (
          <form onSubmit={submit} className="flex gap-2">
            <Select value={kind} onValueChange={(v) => setKind(v as AiToolAlias["kind"])}>
              <SelectTrigger className="w-28" aria-label={t("identifierKind")}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="domain">{t("kind.domain")}</SelectItem>
                <SelectItem value="name">{t("kind.name")}</SelectItem>
              </SelectContent>
            </Select>
            <Input
              value={value}
              onChange={(e) => setValue(e.target.value)}
              placeholder={t(`identifierPlaceholder.${kind}`)}
              aria-label={t(`identifierPlaceholder.${kind}`)}
            />
            <Button type="submit" variant="outline" disabled={add.isPending || !value.trim()}>
              <Plus className="size-4" aria-hidden />
              {t("addIdentifier")}
            </Button>
          </form>
        ) : null}
      </CardContent>
    </Card>
  );
}
