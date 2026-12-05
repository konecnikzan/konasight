"use client";

import { keepPreviousData, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { queryKeys } from "@/features/organizations/api";
import { api } from "@/lib/api/client";
import type {
  AiTool,
  AiToolAlias,
  AiToolCategory,
  AiToolListItem,
  AiToolType,
  ApprovalStatus,
  CatalogEntry,
  InventorySummary,
  Observation,
  Page,
} from "@/lib/api/types";

const BASE = "/ai-tools";

export interface ToolFilters {
  q?: string;
  category?: AiToolCategory;
  approvalStatus?: ApprovalStatus;
  departmentId?: string;
  state: "active" | "archived";
  sort: "name" | "last_observed" | "created";
  offset: number;
}

export const PAGE_SIZE = 50;

function toQuery(filters: ToolFilters): string {
  const params = new URLSearchParams({
    state: filters.state,
    sort: filters.sort,
    limit: String(PAGE_SIZE),
    offset: String(filters.offset),
  });
  if (filters.q?.trim()) params.set("q", filters.q.trim());
  if (filters.category) params.set("category", filters.category);
  if (filters.approvalStatus) params.set("approval_status", filters.approvalStatus);
  if (filters.departmentId) params.set("department_id", filters.departmentId);
  return params.toString();
}

export function useAiTools(orgId: string, filters: ToolFilters) {
  const query = toQuery(filters);
  return useQuery({
    queryKey: queryKeys.aiToolList(orgId, query),
    queryFn: () => api<Page<AiToolListItem>>(`${BASE}?${query}`),
    placeholderData: keepPreviousData,
  });
}

export function useAiTool(orgId: string, id: string) {
  return useQuery({ queryKey: queryKeys.aiTool(orgId, id), queryFn: () => api<AiTool>(`${BASE}/${id}`) });
}

export function useObservations(orgId: string, id: string) {
  return useQuery({
    queryKey: queryKeys.observations(orgId, id),
    queryFn: () => api<Page<Observation>>(`${BASE}/${id}/observations?limit=100`),
  });
}

export function useInventorySummary(orgId: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.summary(orgId),
    queryFn: () => api<InventorySummary>("/dashboard/summary"),
    enabled,
  });
}

export function useCatalogSearch(orgId: string, q: string, enabled: boolean) {
  return useQuery({
    queryKey: queryKeys.catalog(orgId, q),
    queryFn: () => api<CatalogEntry[]>(`${BASE}/catalog?${new URLSearchParams({ q, limit: "6" })}`),
    enabled,
    staleTime: 5 * 60_000,
  });
}

export interface ToolInput {
  name: string;
  vendor: string | null;
  website: string | null;
  category: AiToolCategory;
  tool_type: AiToolType;
  approval_status: ApprovalStatus;
  department_id: string | null;
  owner_user_id: string | null;
  description: string | null;
  business_purpose: string | null;
  notes: string | null;
}

function useInvalidate(orgId: string) {
  const queryClient = useQueryClient();
  return () => void queryClient.invalidateQueries({ queryKey: queryKeys.aiTools(orgId) });
}

export function useCreateAiTool(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (body: ToolInput & { catalog_key: string | null; allow_similar: boolean }) =>
      api<AiTool>(BASE, { method: "POST", body }),
    onSuccess: invalidate,
  });
}

export function useUpdateAiTool(orgId: string, id: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (body: Partial<ToolInput>) => api<AiTool>(`${BASE}/${id}`, { method: "PATCH", body }),
    onSuccess: invalidate,
  });
}

export function useSetArchived(orgId: string, id: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (archived: boolean) =>
      api<AiTool>(`${BASE}/${id}/${archived ? "archive" : "restore"}`, { method: "POST" }),
    onSuccess: invalidate,
  });
}

export function useAddAlias(orgId: string, id: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (body: { kind: AiToolAlias["kind"]; value: string }) =>
      api<AiToolAlias>(`${BASE}/${id}/aliases`, { method: "POST", body }),
    onSuccess: invalidate,
  });
}

export function useRemoveAlias(orgId: string, id: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (aliasId: string) => api<void>(`${BASE}/${id}/aliases/${aliasId}`, { method: "DELETE" }),
    onSuccess: invalidate,
  });
}
