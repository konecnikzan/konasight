"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { queryKeys } from "@/features/organizations/api";
import { api } from "@/lib/api/client";
import type { Department, Page } from "@/lib/api/types";

const BASE = "/organizations/current/departments";

export function useDepartments(orgId: string) {
  return useQuery({
    queryKey: queryKeys.departments(orgId),
    queryFn: () => api<Page<Department>>(`${BASE}?limit=500`),
  });
}

function useInvalidate(orgId: string) {
  const queryClient = useQueryClient();
  return () => {
    void queryClient.invalidateQueries({ queryKey: queryKeys.departments(orgId) });
    void queryClient.invalidateQueries({ queryKey: queryKeys.members(orgId) });
  };
}

export function useCreateDepartment(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (name: string) => api<Department>(BASE, { method: "POST", body: { name } }),
    onSettled: invalidate,
  });
}

export function useRenameDepartment(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: ({ id, name }: { id: string; name: string }) =>
      api<Department>(`${BASE}/${id}`, { method: "PATCH", body: { name } }),
    onSettled: invalidate,
  });
}

export function useDeleteDepartment(orgId: string) {
  const invalidate = useInvalidate(orgId);
  return useMutation({
    mutationFn: (id: string) => api<void>(`${BASE}/${id}`, { method: "DELETE" }),
    onSettled: invalidate,
  });
}
