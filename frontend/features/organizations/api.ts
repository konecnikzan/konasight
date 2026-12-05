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
