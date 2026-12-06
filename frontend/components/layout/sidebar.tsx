"use client";

import { useQueryClient } from "@tanstack/react-query";
import {
  Boxes,
  Building2,
  Check,
  ChevronsUpDown,
  LayoutDashboard,
  LogOut,
  Network,
  Plug,
  Plus,
  SearchCheck,
  UserRound,
  Users,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";

import { Avatar, AvatarFallback } from "@/components/ui/avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Logo } from "@/components/shared/logo";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { Link, usePathname, useRouter } from "@/i18n/navigation";
import { authClient } from "@/lib/auth-client";
import { clearApiSession } from "@/lib/api/client";
import type { Permission } from "@/lib/api/types";
import { cn } from "cn";

interface NavItem {
  href: string;
  label: "overview" | "inventory" | "review" | "integrations" | "organization" | "members" | "departments" | "profile";
  icon: LucideIcon;
  permission?: Permission;
}

// Only sections that exist. New modules are added here as their phase ships.
const MAIN: NavItem[] = [{ href: "/overview", label: "overview", icon: LayoutDashboard }];
const DISCOVERY: NavItem[] = [
  { href: "/inventory", label: "inventory", icon: Boxes, permission: "inventory:read" },
  { href: "/discovery/review", label: "review", icon: SearchCheck, permission: "inventory:read" },
  { href: "/integrations", label: "integrations", icon: Plug, permission: "integrations:read" },
];
const SETTINGS: NavItem[] = [
  { href: "/settings/organization", label: "organization", icon: Building2 },
  { href: "/settings/members", label: "members", icon: Users, permission: "members:read" },
  { href: "/settings/departments", label: "departments", icon: Network },
  { href: "/settings/profile", label: "profile", icon: UserRound },
];

function initials(value: string): string {
  return value
    .split(/[\s@.]+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join("");
}

export function Sidebar() {
  const t = useTranslations("nav");
  const pathname = usePathname();
  const { can } = useActiveOrganization();

  const renderItem = (item: NavItem) => {
    if (item.permission && !can(item.permission)) return null;
    const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
    return (
      <li key={item.href}>
        <Link
          href={item.href}
          aria-current={active ? "page" : undefined}
          className={cn(
            "flex items-center gap-2.5 rounded-md px-2.5 py-1.5 text-sm transition-colors",
            active
              ? "bg-background font-medium text-foreground shadow-xs ring-1 ring-border"
              : "text-sidebar-foreground hover:bg-background/70 hover:text-foreground",
          )}
        >
          <item.icon className={cn("size-4", active ? "text-brand" : "")} aria-hidden />
          {t(item.label)}
        </Link>
      </li>
    );
  };

  return (
    <aside className="flex shrink-0 flex-col gap-4 border-b border-sidebar-border bg-sidebar p-3 md:sticky md:top-0 md:h-svh md:w-60 md:border-r md:border-b-0">
      <div className="px-2 pt-1">
        <Logo />
      </div>
      <OrganizationSwitcher />
      <nav aria-label={t("main")} className="flex-1 space-y-5">
        <ul className="space-y-0.5">{MAIN.map(renderItem)}</ul>
        {DISCOVERY.some((item) => !item.permission || can(item.permission)) ? (
          <div>
            <p className="px-2.5 pb-1.5 text-xs font-medium text-muted-foreground">{t("discovery")}</p>
            <ul className="space-y-0.5">{DISCOVERY.map(renderItem)}</ul>
          </div>
        ) : null}
        <div>
          <p className="px-2.5 pb-1.5 text-xs font-medium text-muted-foreground">{t("settings")}</p>
          <ul className="space-y-0.5">{SETTINGS.map(renderItem)}</ul>
        </div>
      </nav>
      <AccountMenu />
    </aside>
  );
}

function OrganizationSwitcher() {
  const t = useTranslations();
  const { me, organizationId, switchOrganization } = useActiveOrganization();
  const current = me.memberships.find((m) => m.organization_id === organizationId);

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="flex w-full items-center justify-between gap-2 rounded-md border bg-background px-2.5 py-2 text-left text-sm shadow-xs hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
        aria-label={t("nav.switchOrganization")}
      >
        <span className="min-w-0">
          <span className="block truncate font-medium">{current?.organization_name}</span>
          {current ? (
            <span className="block truncate text-xs text-muted-foreground">
              {t(`roles.${current.role}`)}
            </span>
          ) : null}
        </span>
        <ChevronsUpDown className="size-4 shrink-0 text-muted-foreground" aria-hidden />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" className="w-56">
        <DropdownMenuLabel className="text-xs text-muted-foreground">
          {t("nav.switchOrganization")}
        </DropdownMenuLabel>
        {me.memberships.map((m) => (
          <DropdownMenuItem key={m.organization_id} onSelect={() => switchOrganization(m.organization_id)}>
            <span className="flex-1 truncate">{m.organization_name}</span>
            {m.organization_id === organizationId ? <Check className="size-4" aria-hidden /> : null}
          </DropdownMenuItem>
        ))}
        <DropdownMenuSeparator />
        <DropdownMenuItem asChild>
          <Link href="/onboarding">
            <Plus className="size-4" aria-hidden />
            {t("nav.createOrganization")}
          </Link>
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

function AccountMenu() {
  const t = useTranslations("nav");
  const router = useRouter();
  const queryClient = useQueryClient();
  const { me } = useActiveOrganization();
  const name = me.display_name ?? me.email;

  const signOut = async () => {
    await authClient.signOut();
    clearApiSession();
    queryClient.clear();
    router.replace("/sign-in");
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        className="flex w-full items-center gap-2.5 rounded-md px-2 py-1.5 text-left text-sm hover:bg-background/70 focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none"
        aria-label={t("account")}
      >
        <Avatar className="size-7">
          <AvatarFallback className="text-xs">{initials(name)}</AvatarFallback>
        </Avatar>
        <span className="min-w-0">
          <span className="block truncate font-medium">{name}</span>
          <span className="block truncate text-xs text-muted-foreground">{me.email}</span>
        </span>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="top" className="w-56">
        <DropdownMenuItem asChild>
          <Link href="/settings/profile">
            <UserRound className="size-4" aria-hidden />
            {t("profile")}
          </Link>
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => void signOut()}>
          <LogOut className="size-4" aria-hidden />
          {t("signOut")}
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
