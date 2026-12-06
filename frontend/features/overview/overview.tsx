"use client";

import { ArrowRight, Boxes, Network, Plug, ShieldCheck, Users, type LucideIcon } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";

import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/shared/states";
import { PageHeader } from "@/components/shared/page-header";
import { useIntegrations } from "@/features/integrations/api";
import { useInventorySummary } from "@/features/inventory/api";
import { ApprovalBadge } from "@/features/inventory/approval-badge";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { Link } from "@/i18n/navigation";
import type { ApprovalStatus, InventorySummary } from "@/lib/api/types";

interface SetupStep {
  href: string;
  icon: LucideIcon;
  title: "setupEntraTitle" | "setupInventoryTitle" | "setupInviteTitle" | "setupDepartmentsTitle" | "setupSecurityTitle";
  body: "setupEntraBody" | "setupInventoryBody" | "setupInviteBody" | "setupDepartmentsBody" | "setupSecurityBody";
  visible: boolean;
}

/**
 * Counts come only from the AI inventory. No usage metrics are shown: no connected
 * source provides usage evidence yet, and the dashboard never shows numbers it
 * cannot back with evidence.
 */
export function Overview() {
  const t = useTranslations("overview");
  const { organization, organizationId, can } = useActiveOrganization();
  const canRead = can("inventory:read");
  const summary = useInventorySummary(organizationId, canRead);
  const isEmpty = summary.data?.total === 0;
  const canConnect = can("integrations:manage");
  const integrations = useIntegrations(organizationId, canConnect);
  const entra = integrations.data?.find((i) => i.provider === "microsoft_entra");
  const entraOpen = Boolean(entra?.configured) && !["connected", "error"].includes(entra?.status ?? "");

  const steps: SetupStep[] = [
    { href: "/integrations", icon: Plug, title: "setupEntraTitle", body: "setupEntraBody", visible: canConnect && entraOpen },
    { href: "/inventory", icon: Boxes, title: "setupInventoryTitle", body: "setupInventoryBody", visible: can("inventory:manage") && isEmpty },
    { href: "/settings/members", icon: Users, title: "setupInviteTitle", body: "setupInviteBody", visible: can("members:invite") },
    { href: "/settings/departments", icon: Network, title: "setupDepartmentsTitle", body: "setupDepartmentsBody", visible: can("departments:manage") },
    { href: "/settings/profile", icon: ShieldCheck, title: "setupSecurityTitle", body: "setupSecurityBody", visible: true },
  ];

  return (
    <>
      <PageHeader title={t("title")} description={t("subtitle", { organization: organization?.name ?? "" })} />
      <div className="space-y-8">
        {!canRead ? null : summary.isLoading ? (
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-busy="true">
            {Array.from({ length: 4 }, (_, i) => (
              <Skeleton key={i} className="h-24" />
            ))}
          </div>
        ) : summary.error ? (
          <ErrorState error={summary.error} onRetry={() => void summary.refetch()} />
        ) : isEmpty || !summary.data ? (
          <EmptyState icon={Boxes} title={t("inventoryEmptyTitle")} description={t("inventoryEmptyBody")} />
        ) : (
          <SummaryView summary={summary.data} />
        )}

        <section aria-labelledby="setup-heading" className="space-y-3">
          <h2 id="setup-heading" className="text-sm font-medium">
            {t("setupTitle")}
          </h2>
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {steps
              .filter((s) => s.visible)
              .map((step) => (
                <li key={step.href}>
                  <Link
                    href={step.href}
                    className="group flex h-full flex-col gap-2 rounded-lg border bg-card p-4 transition-colors hover:border-foreground/20"
                  >
                    <step.icon className="size-4 text-brand" aria-hidden />
                    <span className="text-sm font-medium">{t(step.title)}</span>
                    <span className="flex-1 text-sm text-muted-foreground">{t(step.body)}</span>
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground group-hover:text-foreground">
                      {t("open")} <ArrowRight className="size-3" aria-hidden />
                    </span>
                  </Link>
                </li>
              ))}
          </ul>
        </section>
      </div>
    </>
  );
}

function count(summary: InventorySummary, statuses: ApprovalStatus[]): number {
  return statuses.reduce((sum, s) => sum + (summary.by_approval_status[s] ?? 0), 0);
}

function SummaryView({ summary }: { summary: InventorySummary }) {
  const t = useTranslations("overview");
  const format = useFormatter();
  const stats = [
    { label: t("statTotal"), value: summary.total, href: "/inventory" },
    { label: t("statApproved"), value: count(summary, ["approved", "approved_with_restrictions"]) },
    { label: t("statNeedsReview"), value: count(summary, ["needs_review", "discovered"]) },
    { label: t("statRestricted"), value: count(summary, ["restricted", "blocked"]) },
  ];

  return (
    <section aria-label={t("statTotal")} className="space-y-6">
      <div className="space-y-2">
        <dl className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          {stats.map((stat) => (
            <div key={stat.label} className="rounded-lg border bg-card p-4">
              <dt className="text-sm text-muted-foreground">{stat.label}</dt>
              <dd className="mt-1 text-2xl font-semibold tabular-nums">{format.number(stat.value, "integer")}</dd>
            </div>
          ))}
        </dl>
        <p className="text-xs text-muted-foreground">
          {t("statAdded", { count: summary.added_last_30_days })} · {t("basis")}
        </p>
      </div>

      <div className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-medium">{t("recentTitle")}</h2>
          <Link href="/inventory" className="inline-flex items-center gap-1 text-xs font-medium text-muted-foreground hover:text-foreground">
            {t("viewInventory")} <ArrowRight className="size-3" aria-hidden />
          </Link>
        </div>
        <ul className="divide-y rounded-lg border">
          {summary.recent.map((tool) => (
            <li key={tool.id} className="flex items-center justify-between gap-3 px-4 py-2.5">
              <Link href={`/inventory/${tool.id}`} className="min-w-0 truncate text-sm font-medium hover:underline">
                {tool.name}
                {tool.vendor ? <span className="ml-2 font-normal text-muted-foreground">{tool.vendor}</span> : null}
              </Link>
              <ApprovalBadge status={tool.approval_status} />
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
