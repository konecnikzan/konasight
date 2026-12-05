"use client";

import { ArrowRight, Boxes, Network, ShieldCheck, Users, type LucideIcon } from "lucide-react";
import { useTranslations } from "next-intl";

import { EmptyState } from "@/components/shared/states";
import { PageHeader } from "@/components/shared/page-header";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { Link } from "@/i18n/navigation";

interface SetupStep {
  href: string;
  icon: LucideIcon;
  title: "setupInviteTitle" | "setupDepartmentsTitle" | "setupSecurityTitle";
  body: "setupInviteBody" | "setupDepartmentsBody" | "setupSecurityBody";
  visible: boolean;
}

/**
 * Phase 0 overview. It shows no metrics: there is no inventory data yet, and the
 * dashboard must never display numbers it cannot back with evidence.
 */
export function Overview() {
  const t = useTranslations("overview");
  const { organization, can } = useActiveOrganization();

  const steps: SetupStep[] = [
    { href: "/settings/members", icon: Users, title: "setupInviteTitle", body: "setupInviteBody", visible: can("members:invite") },
    { href: "/settings/departments", icon: Network, title: "setupDepartmentsTitle", body: "setupDepartmentsBody", visible: can("departments:manage") },
    { href: "/settings/profile", icon: ShieldCheck, title: "setupSecurityTitle", body: "setupSecurityBody", visible: true },
  ];

  return (
    <>
      <PageHeader title={t("title")} description={t("subtitle", { organization: organization?.name ?? "" })} />
      <div className="space-y-8">
        <EmptyState icon={Boxes} title={t("inventoryEmptyTitle")} description={t("inventoryEmptyBody")} />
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
