"use client";

import { ArrowRight, EyeOff, Link2, Plus, RotateCcw, SearchCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/shared/states";
import { PageHeader } from "@/components/shared/page-header";
import { useIntegrations } from "@/features/integrations/api";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { Link } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/client";
import { DISCOVERED_APP_STATUSES, type DiscoveredApplication, type DiscoveredAppStatus } from "@/lib/api/types";
import { cn } from "cn";

import { useCreateToolFromApp, useDiscoveredApps, useIgnoreApp, useLinkApp, useReopenApp, useToolOptions } from "./api";

type Filter = DiscoveredAppStatus | "all";
const FILTERS: Filter[] = [...DISCOVERED_APP_STATUSES, "all"];

export function ReviewQueue() {
  const t = useTranslations("review");
  const { organizationId, can } = useActiveOrganization();
  const [filter, setFilter] = useState<Filter>("pending_review");
  const apps = useDiscoveredApps(organizationId, filter);
  const integrations = useIntegrations(organizationId, can("integrations:read"));
  const anyConnected = integrations.data?.some((i) => i.status === "connected" || i.status === "error");

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} />
      <div className="space-y-4">
        <div className="inline-flex flex-wrap rounded-md border p-0.5" role="group">
          {FILTERS.map((f) => (
            <button
              key={f}
              type="button"
              aria-pressed={filter === f}
              onClick={() => setFilter(f)}
              className={cn(
                "rounded-[5px] px-3 py-1 text-sm transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
                filter === f ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
              )}
            >
              {t(`filter.${f}`)}
            </button>
          ))}
        </div>

        {apps.isLoading ? (
          <TableSkeleton rows={5} />
        ) : apps.error ? (
          <ErrorState error={apps.error} onRetry={() => void apps.refetch()} />
        ) : !apps.data?.items.length ? (
          integrations.data && !anyConnected ? (
            <EmptyState
              icon={SearchCheck}
              title={t("noIntegration")}
              action={
                <Button variant="outline" asChild>
                  <Link href="/integrations">
                    {t("goIntegrations")} <ArrowRight className="size-4" aria-hidden />
                  </Link>
                </Button>
              }
            />
          ) : (
            <p className="rounded-lg border border-dashed px-6 py-10 text-center text-sm text-muted-foreground">
              {filter === "pending_review" ? t("emptyPending") : t("empty")}
            </p>
          )
        ) : (
          <ul className="divide-y rounded-lg border">
            {apps.data.items.map((app) => (
              <AppRow key={app.id} app={app} canManage={can("inventory:manage")} />
            ))}
          </ul>
        )}
      </div>
    </>
  );
}

export function AppRow({ app, canManage }: { app: DiscoveredApplication; canManage: boolean }) {
  const t = useTranslations("review");
  const tInv = useTranslations("inventory");
  const { organizationId } = useActiveOrganization();
  const ignore = useIgnoreApp(organizationId);
  const reopen = useReopenApp(organizationId);
  const errorMessage = useErrorMessage();
  const s = app.signals;
  const open = app.status === "pending_review";

  const act = (mutation: typeof ignore, done: string) =>
    mutation.mutate(
      { id: app.id },
      { onSuccess: () => toast.success(done), onError: (e) => toast.error(errorMessage(e)) },
    );

  return (
    <li className="flex flex-col gap-3 px-4 py-3 lg:flex-row lg:items-start lg:justify-between">
      <div className="min-w-0 space-y-1">
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium">{app.name}</span>
          {app.publisher ? <span className="text-sm text-muted-foreground">{app.publisher}</span> : null}
          <Badge variant="outline">{t(`reason.${app.reason}`)}</Badge>
          {app.removed_at ? <Badge variant="secondary">{t("removed")}</Badge> : null}
        </div>
        {app.domains.length ? (
          <p className="truncate font-mono text-xs text-muted-foreground">{app.domains.join(", ")}</p>
        ) : null}
        <p className="text-xs text-muted-foreground">
          {t("from", { source: tInv(`source.${app.provider}`) })} ·{" "}
          {t("users", { users: s.assigned_users ?? 0 })} {t("groups", { groups: s.assigned_groups ?? 0 })}
          {s.application_permissions?.length ? ` · ${t("permissions", { count: s.application_permissions.length })}` : ""}
        </p>
        {app.tool ? (
          <p className="text-sm">
            {t("linkedTo")}{" "}
            <Link href={`/inventory/${app.tool.id}`} className="font-medium hover:underline">
              {app.tool.name}
            </Link>
          </p>
        ) : open && app.suggested_tools.length ? (
          <p className="text-sm text-muted-foreground">
            {t("suggestions")} {app.suggested_tools.map((tool) => tool.name).join(", ")}
          </p>
        ) : null}
      </div>
      {canManage ? (
        <div className="flex shrink-0 flex-wrap gap-2">
          {open ? (
            <>
              <LinkDialog app={app} />
              <AddButton app={app} />
              <Button variant="ghost" size="sm" disabled={ignore.isPending} onClick={() => act(ignore, t("ignored"))}>
                <EyeOff className="size-4" aria-hidden />
                {t("ignore")}
              </Button>
            </>
          ) : app.status === "ignored" ? (
            <Button variant="outline" size="sm" disabled={reopen.isPending} onClick={() => act(reopen, t("reopened"))}>
              <RotateCcw className="size-4" aria-hidden />
              {t("reopen")}
            </Button>
          ) : null}
        </div>
      ) : null}
    </li>
  );
}

function LinkDialog({ app }: { app: DiscoveredApplication }) {
  const t = useTranslations("review");
  const tCommon = useTranslations("common");
  const { organizationId } = useActiveOrganization();
  const [open, setOpen] = useState(false);
  const [toolId, setToolId] = useState(app.suggested_tools.find((tool) => !tool.archived)?.id ?? "");
  const tools = useToolOptions(organizationId, open);
  const link = useLinkApp(organizationId);
  const errorMessage = useErrorMessage();

  const submit = () =>
    link.mutate(
      { id: app.id, body: { ai_tool_id: toolId } },
      {
        onSuccess: (result) => {
          setOpen(false);
          toast.success(t("linked", { name: result.tool?.name ?? "" }));
        },
        onError: (e) => toast.error(errorMessage(e)),
      },
    );

  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button variant="outline" size="sm">
          <Link2 className="size-4" aria-hidden />
          {t("link")}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>{t("linkTitle", { name: app.name })}</DialogTitle>
          <DialogDescription>{t("linkDescription")}</DialogDescription>
        </DialogHeader>
        <Select value={toolId} onValueChange={setToolId}>
          <SelectTrigger className="w-full" aria-label={t("chooseTool")}>
            <SelectValue placeholder={t("chooseTool")} />
          </SelectTrigger>
          <SelectContent>
            {tools.data?.items.map((tool) => (
              <SelectItem key={tool.id} value={tool.id}>
                {tool.name}
              </SelectItem>
            ))}
          </SelectContent>
        </Select>
        <DialogFooter>
          <Button variant="outline" onClick={() => setOpen(false)}>
            {tCommon("cancel")}
          </Button>
          <Button onClick={submit} disabled={!toolId || link.isPending}>
            {t("link")}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

function AddButton({ app }: { app: DiscoveredApplication }) {
  const t = useTranslations("review");
  const tCommon = useTranslations("common");
  const { organizationId } = useActiveOrganization();
  const create = useCreateToolFromApp(organizationId);
  const errorMessage = useErrorMessage();
  const [similar, setSimilar] = useState<string[] | null>(null);

  const submit = (allowSimilar: boolean) =>
    create.mutate(
      { id: app.id, body: { allow_similar: allowSimilar } },
      {
        onSuccess: () => {
          setSimilar(null);
          toast.success(t("added"));
        },
        onError: (e) => {
          if (e instanceof ApiError && e.code === "possible_duplicate") {
            const matches = (e.details.matches as { name: string }[] | undefined) ?? [];
            setSimilar(matches.map((m) => m.name));
          } else {
            toast.error(errorMessage(e));
          }
        },
      },
    );

  return (
    <>
      <Button variant="outline" size="sm" disabled={create.isPending} onClick={() => submit(false)}>
        <Plus className="size-4" aria-hidden />
        {t("add")}
      </Button>
      <Dialog open={similar !== null} onOpenChange={(o) => (o ? null : setSimilar(null))}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>{t("addSimilarTitle")}</DialogTitle>
            <DialogDescription>{similar?.join(", ")}</DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setSimilar(null)}>
              {tCommon("cancel")}
            </Button>
            <Button onClick={() => submit(true)} disabled={create.isPending}>
              {t("addAnyway")}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}
