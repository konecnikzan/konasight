"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { queryKeys } from "@/features/organizations/api";
import { api } from "@/lib/api/client";
import type { AiToolListItem, DiscoveredApplication, DiscoveredAppStatus, Page } from "@/lib/api/types";

const BASE = "/discovery/applications";

export function useDiscoveredApps(orgId: string, status: DiscoveredAppStatus | "all", enabled = true) {
  const query = status === "all" ? "" : `status=${status}&`;
  return useQuery({
    queryKey: queryKeys.discoveredList(orgId, status),
    queryFn: () => api<Page<DiscoveredApplication>>(`${BASE}?${query}limit=200`),
    placeholderData: keepPreviousData,
    enabled,
  });
}

/** Active tools to link an application to. */
export function useToolOptions(orgId: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.toolOptions(orgId),
    queryFn: () => api<Page<AiToolListItem>>("/ai-tools?state=active&sort=name&limit=500"),
    enabled,
  });
}

function useAction<TBody>(orgId: string, path: (id: string) => string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, body }: { id: string; body?: TBody }) =>
      api<DiscoveredApplication>(path(id), { method: "POST", body }),
    onSuccess: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.discovered(orgId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.aiTools(orgId) });
    },
  });
}

export const useLinkApp = (orgId: string) =>
  useAction<{ ai_tool_id: string }>(orgId, (id) => `${BASE}/${id}/link`);
export const useCreateToolFromApp = (orgId: string) =>
  useAction<{ allow_similar: boolean }>(orgId, (id) => `${BASE}/${id}/create-tool`);
export const useIgnoreApp = (orgId: string) => useAction<never>(orgId, (id) => `${BASE}/${id}/ignore`);
export const useReopenApp = (orgId: string) => useAction<never>(orgId, (id) => `${BASE}/${id}/reopen`);
