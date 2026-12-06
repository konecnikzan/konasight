"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { queryKeys } from "@/features/organizations/api";
import { api } from "@/lib/api/client";
import type { ConnectCallbackResult, Integration, SyncRun } from "@/lib/api/types";

const ENTRA = "/integrations/microsoft-entra";

const inProgress = (run: SyncRun | null | undefined) =>
  run?.status === "queued" || run?.status === "running";

export function useIntegrations(orgId: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.integrations(orgId),
    queryFn: () => api<Integration[]>("/integrations"),
    enabled,
    // Follow a running sync until it finishes.
    refetchInterval: (query) => (query.state.data?.some((i) => inProgress(i.latest_run)) ? 3000 : false),
  });
}

export function useSyncRuns(orgId: string, enabled: boolean, poll: boolean) {
  return useQuery({
    queryKey: queryKeys.syncRuns(orgId),
    queryFn: () => api<SyncRun[]>(`${ENTRA}/sync-runs?limit=10`),
    enabled,
    refetchInterval: poll ? 3000 : false,
  });
}

function useInvalidate(orgId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.integrations(orgId) });
    void queryClient.invalidateQueries({ queryKey: queryKeys.discovered(orgId) });
    void queryClient.invalidateQueries({ queryKey: queryKeys.aiTools(orgId) });
  };
}

export function useStartConnect() {
  return useMutation({
    mutationFn: () => api<{ url: string }>(`${ENTRA}/connect`, { method: "POST" }),
  });
}

/** The callback parameters Microsoft returned, passed through to the backend unchanged. */
export interface CallbackParams {
  state: string;
  code?: string;
  tenant?: string;
  admin_consent?: string;
  error?: string;
}

export function useCompleteConnect(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (body: CallbackParams) =>
      api<ConnectCallbackResult>(`${ENTRA}/callback`, { method: "POST", body }),
    onSuccess: (result) => {
      if (result.integration) invalidate();
    },
  });
}

export function useRequestSync(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: () => api<SyncRun>(`${ENTRA}/sync`, { method: "POST" }),
    onSettled: invalidate,
  });
}

export function useDisconnect(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: () => api<Integration>(ENTRA, { method: "DELETE" }),
    onSuccess: invalidate,
  });
}
