"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { queryKeys } from "@/features/organizations/api";
import { api } from "@/lib/api/client";
import type { Invitation, InvitationAccepted, InvitationCreated, Member, Page, Role } from "@/lib/api/types";

export function useMembers(orgId: string) {
  return useQuery({
    queryKey: queryKeys.members(orgId),
    queryFn: () => api<Page<Member>>("/members?limit=500"),
  });
}

export function useInvitations(orgId: string, enabled = true) {
  return useQuery({
    queryKey: queryKeys.invitations(orgId),
    queryFn: () => api<Page<Invitation>>("/members/invitations?limit=500"),
    enabled,
  });
}

export function useUpdateMember(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: ({ id, ...body }: { id: string; role?: Role; department_id?: string | null }) =>
      api<Member>(`/members/${id}`, { method: "PATCH", body }),
    onSettled: () => {
      void queryClient.invalidateQueries({ queryKey: queryKeys.members(orgId) });
      void queryClient.invalidateQueries({ queryKey: queryKeys.departments(orgId) });
    },
  });
}

export function useRemoveMember(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/members/${id}`, { method: "DELETE" }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.members(orgId) }),
  });
}

export function useCreateInvitation(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (body: { email: string; role: Role; department_id: string | null }) =>
      api<InvitationCreated>("/members/invitations", { method: "POST", body }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.invitations(orgId) }),
  });
}

export function useRevokeInvitation(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (id: string) => api<void>(`/members/invitations/${id}`, { method: "DELETE" }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: queryKeys.invitations(orgId) }),
  });
}

export function useAcceptInvitation() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (token: string) =>
      api<InvitationAccepted>("/invitations/accept", { method: "POST", body: { token }, scoped: false }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: queryKeys.me }),
  });
}
