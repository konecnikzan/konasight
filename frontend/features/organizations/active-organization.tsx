"use client";

import { createContext, use, useEffect, useMemo, useState, type ReactNode } from "react";

import { setActiveOrganizationId } from "@/lib/api/client";
import type { CurrentOrganization, Me, Permission } from "@/lib/api/types";

import { useCurrentOrganization } from "./api";

const STORAGE_KEY = "konasight.activeOrganization";

interface ActiveOrganizationValue {
  me: Me;
  organizationId: string;
  organization: CurrentOrganization | undefined;
  isLoading: boolean;
  error: unknown;
  switchOrganization: (id: string) => void;
  can: (permission: Permission) => boolean;
}

const ActiveOrganizationContext = createContext<ActiveOrganizationValue | null>(null);

function pickOrganization(me: Me): string {
  const stored = typeof window === "undefined" ? null : window.localStorage.getItem(STORAGE_KEY);
  const ids = me.memberships.map((m) => m.organization_id);
  return stored && ids.includes(stored) ? stored : ids[0];
}

/**
 * Holds the organization the user is working in. The id is only a selector
 * sent as X-Organization-Id; the backend resolves access through membership.
 * Requires `me.memberships` to be non-empty (the shell routes to onboarding otherwise).
 */
export function ActiveOrganizationProvider({ me, children }: { me: Me; children: ReactNode }) {
  const [organizationId, setOrganizationId] = useState(() => pickOrganization(me));
  // Keep the API client in sync before any child query runs.
  setActiveOrganizationId(organizationId);

  useEffect(() => {
    window.localStorage.setItem(STORAGE_KEY, organizationId);
  }, [organizationId]);

  const current = useCurrentOrganization(organizationId);

  const value = useMemo<ActiveOrganizationValue>(
    () => ({
      me,
      organizationId,
      organization: current.data,
      isLoading: current.isLoading,
      error: current.error,
      switchOrganization: setOrganizationId,
      can: (permission) => current.data?.permissions.includes(permission) ?? false,
    }),
    [me, organizationId, current.data, current.isLoading, current.error],
  );

  return <ActiveOrganizationContext value={value}>{children}</ActiveOrganizationContext>;
}

export function useActiveOrganization(): ActiveOrganizationValue {
  const value = use(ActiveOrganizationContext);
  if (!value) throw new Error("useActiveOrganization must be used within ActiveOrganizationProvider");
  return value;
}
