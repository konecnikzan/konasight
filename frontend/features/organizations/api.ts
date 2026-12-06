"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api/client";
import type { CurrentOrganization, Locale, Me, Organization } from "@/lib/api/types";

export const queryKeys = {
  me: ["me"] as const,
  /** Every tenant-scoped key starts with the organization id. */
  org: (orgId: string) => ["org", orgId] as const,
  currentOrg: (orgId: string) => ["org", orgId, "current"] as const,
  members: (orgId: string) => ["org", orgId, "members"] as const,
  invitations: (orgId: string) => ["org", orgId, "invitations"] as const,
  departments: (orgId: string) => ["org", orgId, "departments"] as const,
  aiTools: (orgId: string) => ["org", orgId, "ai-tools"] as const,
  aiToolList: (orgId: string, params: string) => ["org", orgId, "ai-tools", "list", params] as const,
  aiTool: (orgId: string, id: string) => ["org", orgId, "ai-tools", "detail", id] as const,
  observations: (orgId: string, id: string) => ["org", orgId, "ai-tools", "observations", id] as const,
  summary: (orgId: string) => ["org", orgId, "ai-tools", "summary"] as const,
  catalog: (orgId: string, q: string) => ["org", orgId, "catalog", q] as const,
  integrations: (orgId: string) => ["org", orgId, "integrations"] as const,
  syncRuns: (orgId: string) => ["org", orgId, "integrations", "runs"] as const,
  discovered: (orgId: string) => ["org", orgId, "discovered"] as const,
  discoveredList: (orgId: string, status: string) => ["org", orgId, "discovered", status] as const,
  toolOptions: (orgId: string) => ["org", orgId, "ai-tools", "options"] as const,
};

export function useMe() {
  return useQuery({ queryKey: queryKeys.me, queryFn: () => api<Me>("/me", { scoped: false }) });
}

export function useUpdateMe() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { display_name?: string; locale?: Locale | null }) =>
      api<Me>("/me", { method: "PATCH", body, scoped: false }),
    onSuccess: (me) => queryClient.setQueryData(queryKeys.me, me),
  });
}

export function useCurrentOrganization(orgId: string | null) {
  return useQuery({
    queryKey: queryKeys.currentOrg(orgId ?? "none"),
    queryFn: () => api<CurrentOrganization>("/organizations/current"),
    enabled: Boolean(orgId),
  });
}

export function useCreateOrganization() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { name: string; default_locale: Locale }) =>
      api<Organization>("/organizations", { method: "POST", body, scoped: false }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.me }),
  });
}

export function useUpdateOrganization(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { name?: string; default_locale?: Locale }) =>
      api<CurrentOrganization>("/organizations/current", { method: "PATCH", body }),
    onSuccess: (org) => {
      queryClient.setQueryData(queryKeys.currentOrg(orgId), org);
      void queryClient.invalidateQueries({ queryKey: queryKeys.me });
    },
  });
}
