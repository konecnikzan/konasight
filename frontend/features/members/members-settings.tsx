"use client";

import { Trash2, Users } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { toast } from "sonner";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/shared/states";
import { useDepartments } from "@/features/departments/api";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { ROLES, type Member, type Role } from "@/lib/api/types";

import { useInvitations, useMembers, useRemoveMember, useRevokeInvitation, useUpdateMember } from "./api";
import { InviteDialog } from "./invite-dialog";
import { RoleSelectItems } from "./role-select";

const NO_DEPARTMENT = "__none__";

export function MembersSettings() {
  const t = useTranslations("settings.members");
  const { organization, organizationId, can } = useActiveOrganization();
  const members = useMembers(organizationId);
  const isOwner = organization?.role === "owner";
  // Mirrors the backend rule: only owners can grant or modify the owner role.
  const assignableRoles: Role[] = isOwner ? ROLES : ROLES.filter((r) => r !== "owner");

  return (
    <>
      <PageHeader
        title={t("title")}
        description={t("description", { organization: organization?.name ?? "" })}
        actions={can("members:invite") ? <InviteDialog orgId={organizationId} assignableRoles={assignableRoles} /> : null}
      />
      <div className="space-y-10">
        {members.isLoading ? (
          <TableSkeleton />
        ) : members.error ? (
          <ErrorState error={members.error} onRetry={() => void members.refetch()} />
        ) : members.data && members.data.items.length > 0 ? (
          <MembersTable members={members.data.items} assignableRoles={assignableRoles} isOwner={isOwner} />
        ) : (
          <EmptyState icon={Users} title={t("count", { count: 0 })} />
        )}
        {can("members:invite") ? <PendingInvitations isOwner={isOwner} /> : null}
      </div>
    </>
  );
}

function MembersTable({
  members,
  assignableRoles,
  isOwner,
}: {
  members: Member[];
  assignableRoles: Role[];
  isOwner: boolean;
}) {
  const t = useTranslations();
  const format = useFormatter();
  const errorMessage = useErrorMessage();
  const { me, organization, organizationId, can } = useActiveOrganization();
  const departments = useDepartments(organizationId);
  const update = useUpdateMember(organizationId);
  const remove = useRemoveMember(organizationId);
  const onError = (e: unknown) => toast.error(errorMessage(e));
  const ownerCount = members.filter((m) => m.role === "owner").length;

  return (
    <div className="rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("settings.members.columnMember")}</TableHead>
            <TableHead className="w-48">{t("settings.members.columnRole")}</TableHead>
            <TableHead className="w-48">{t("settings.members.columnDepartment")}</TableHead>
            <TableHead className="w-32">{t("settings.members.columnJoined")}</TableHead>
            <TableHead className="w-12"><span className="sr-only">{t("common.actions")}</span></TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {members.map((member) => {
            const isSelf = member.user.id === me.id;
            const name = member.user.display_name ?? member.user.email;
            const isLastOwner = member.role === "owner" && ownerCount <= 1;
            // Mirrors backend rules; the API remains the authority.
            const canEditRole = can("members:update") && (isOwner || member.role !== "owner") && !isLastOwner;
            const canRemove = can("members:remove") && !isSelf && (isOwner || member.role !== "owner");
            return (
              <TableRow key={member.id}>
                <TableCell>
                  <div className="flex items-center gap-2">
                    <span className="font-medium">{name}</span>
                    {isSelf ? <Badge variant="secondary">{t("common.you")}</Badge> : null}
                  </div>
                  <div className="text-xs text-muted-foreground">{member.user.email}</div>
                </TableCell>
                <TableCell>
                  {canEditRole ? (
                    <Select
                      value={member.role}
                      onValueChange={(role) =>
                        update.mutate(
                          { id: member.id, role: role as Role },
                          { onSuccess: () => toast.success(t("settings.members.roleUpdated")), onError },
                        )
                      }
                    >
                      <SelectTrigger size="sm" className="w-full" aria-label={`${t("settings.members.columnRole")}: ${name}`}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <RoleSelectItems roles={assignableRoles} />
                      </SelectContent>
                    </Select>
                  ) : (
                    <span className="text-sm">{t(`roles.${member.role}`)}</span>
                  )}
                </TableCell>
                <TableCell>
                  {can("members:update") ? (
                    <Select
                      value={member.department?.id ?? NO_DEPARTMENT}
                      onValueChange={(value) =>
                        update.mutate(
                          { id: member.id, department_id: value === NO_DEPARTMENT ? null : value },
                          { onSuccess: () => toast.success(t("settings.members.departmentUpdated")), onError },
                        )
                      }
                    >
                      <SelectTrigger size="sm" className="w-full" aria-label={`${t("settings.members.columnDepartment")}: ${name}`}>
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value={NO_DEPARTMENT}>{t("settings.members.noDepartment")}</SelectItem>
                        {departments.data?.items.map((d) => (
                          <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                        ))}
                      </SelectContent>
                    </Select>
                  ) : (
                    <span className="text-sm text-muted-foreground">{member.department?.name ?? "—"}</span>
                  )}
                </TableCell>
                <TableCell className="text-sm text-muted-foreground">
                  {format.dateTime(new Date(member.created_at), "short")}
                </TableCell>
                <TableCell>
                  {canRemove ? (
                    <ConfirmDialog
                      trigger={
                        <Button variant="ghost" size="icon" aria-label={`${t("common.remove")}: ${name}`}>
                          <Trash2 className="size-4" />
                        </Button>
                      }
                      title={t("settings.members.removeTitle")}
                      description={t("settings.members.removeBody", { name, organization: organization?.name ?? "" })}
                      confirmLabel={t("common.remove")}
                      onConfirm={() =>
                        remove.mutate(member.id, {
                          onSuccess: () => toast.success(t("settings.members.removed")),
                          onError,
                        })
                      }
                    />
                  ) : null}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
    </div>
  );
}

function PendingInvitations({ isOwner }: { isOwner: boolean }) {
  const t = useTranslations();
  const format = useFormatter();
  const errorMessage = useErrorMessage();
  const { organizationId } = useActiveOrganization();
  const invitations = useInvitations(organizationId);
  const revoke = useRevokeInvitation(organizationId);

  return (
    <section aria-labelledby="pending-heading" className="space-y-3">
      <h2 id="pending-heading" className="text-sm font-medium">
        {t("settings.members.pendingTitle")}
      </h2>
      {invitations.isLoading ? (
        <TableSkeleton rows={2} />
      ) : invitations.error ? (
        <ErrorState error={invitations.error} onRetry={() => void invitations.refetch()} />
      ) : !invitations.data?.items.length ? (
        <p className="text-sm text-muted-foreground">{t("settings.members.pendingEmpty")}</p>
      ) : (
        <div className="rounded-lg border">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>{t("settings.members.email")}</TableHead>
                <TableHead className="w-48">{t("settings.members.columnRole")}</TableHead>
                <TableHead className="w-48">{t("settings.members.columnDepartment")}</TableHead>
                <TableHead className="w-32">{t("settings.members.columnExpires")}</TableHead>
                <TableHead className="w-24"><span className="sr-only">{t("common.actions")}</span></TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {invitations.data.items.map((inv) => (
                <TableRow key={inv.id}>
                  <TableCell className="font-medium">{inv.email}</TableCell>
                  <TableCell className="text-sm">{t(`roles.${inv.role}`)}</TableCell>
                  <TableCell className="text-sm text-muted-foreground">{inv.department?.name ?? "—"}</TableCell>
                  <TableCell className="text-sm text-muted-foreground">
                    {inv.is_expired ? (
                      <Badge variant="outline">{t("settings.members.expired")}</Badge>
                    ) : (
                      format.dateTime(new Date(inv.expires_at), "short")
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    {isOwner || inv.role !== "owner" ? (
                      <ConfirmDialog
                        trigger={<Button variant="ghost" size="sm">{t("settings.members.revoke")}</Button>}
                        title={t("settings.members.revokeTitle")}
                        description={t("settings.members.revokeBody", { email: inv.email })}
                        confirmLabel={t("settings.members.revoke")}
                        onConfirm={() =>
                          revoke.mutate(inv.id, {
                            onSuccess: () => toast.success(t("settings.members.revoked")),
                            onError: (e) => toast.error(errorMessage(e)),
                          })
                        }
                      />
                    ) : null}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </div>
      )}
    </section>
  );
}
