"use client";

import { Network, Pencil, Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { toast } from "sonner";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { ConfirmDialog } from "@/components/shared/confirm-dialog";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/shared/states";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import type { Department } from "@/lib/api/types";

import { useCreateDepartment, useDeleteDepartment, useDepartments, useRenameDepartment } from "./api";

export function DepartmentsSettings() {
  const t = useTranslations("settings.departments");
  const { organizationId, can } = useActiveOrganization();
  const departments = useDepartments(organizationId);
  const canManage = can("departments:manage");

  return (
    <>
      <PageHeader title={t("title")} description={t("description")} actions={canManage ? <DepartmentDialog mode="create" /> : null} />
      {departments.isLoading ? (
        <TableSkeleton />
      ) : departments.error ? (
        <ErrorState error={departments.error} onRetry={() => void departments.refetch()} />
      ) : !departments.data?.items.length ? (
        <EmptyState icon={Network} title={t("empty")} description={t("emptyBody")} action={canManage ? <DepartmentDialog mode="create" /> : null} />
      ) : (
        <DepartmentsTable departments={departments.data.items} canManage={canManage} />
      )}
    </>
  );
}

function DepartmentsTable({ departments, canManage }: { departments: Department[]; canManage: boolean }) {
  const t = useTranslations();
  const { organizationId } = useActiveOrganization();
  const remove = useDeleteDepartment(organizationId);
  const errorMessage = useErrorMessage();

  return (
    <div className="rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("settings.departments.name")}</TableHead>
            <TableHead className="w-40">{t("settings.departments.columnMembers")}</TableHead>
            {canManage ? <TableHead className="w-24"><span className="sr-only">{t("common.actions")}</span></TableHead> : null}
          </TableRow>
        </TableHeader>
        <TableBody>
          {departments.map((d) => (
            <TableRow key={d.id}>
              <TableCell className="font-medium">{d.name}</TableCell>
              <TableCell className="text-sm text-muted-foreground">
                {t("settings.departments.members", { count: d.member_count })}
              </TableCell>
              {canManage ? (
                <TableCell className="text-right">
                  <div className="flex justify-end gap-1">
                    <DepartmentDialog mode="rename" department={d} />
                    <ConfirmDialog
                      trigger={
                        <Button variant="ghost" size="icon" aria-label={`${t("common.delete")}: ${d.name}`}>
                          <Trash2 className="size-4" />
                        </Button>
                      }
                      title={t("settings.departments.deleteTitle")}
                      description={t("settings.departments.deleteBody", { name: d.name })}
                      confirmLabel={t("common.delete")}
                      onConfirm={() =>
                        remove.mutate(d.id, {
                          onSuccess: () => toast.success(t("settings.departments.deleted")),
                          onError: (e) => toast.error(errorMessage(e)),
                        })
                      }
                    />
                  </div>
                </TableCell>
              ) : null}
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

export function DepartmentDialog({ mode, department }: { mode: "create" | "rename"; department?: Department }) {
  const t = useTranslations();
  const { organizationId } = useActiveOrganization();
  const create = useCreateDepartment(organizationId);
  const rename = useRenameDepartment(organizationId);
  const mutation = mode === "create" ? create : rename;
  const errorMessage = useErrorMessage();
  const [open, setOpen] = useState(false);
  const [name, setName] = useState(department?.name ?? "");
  const [validation, setValidation] = useState<string | undefined>();

  const submit = (event: FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (!trimmed) return setValidation(t("validation.required"));
    if (trimmed.length > 120) return setValidation(t("validation.maxLength", { max: 120 }));
    setValidation(undefined);
    const done = {
      onSuccess: () => {
        toast.success(t(mode === "create" ? "settings.departments.created" : "settings.departments.renamed"));
        setOpen(false);
        if (mode === "create") setName("");
      },
    };
    if (mode === "create") create.mutate(trimmed, done);
    else if (department) rename.mutate({ id: department.id, name: trimmed }, done);
  };

  const error = validation ?? (mutation.error ? errorMessage(mutation.error) : undefined);

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) {
          mutation.reset();
          setValidation(undefined);
          setName(department?.name ?? "");
        }
      }}
    >
      <DialogTrigger asChild>
        {mode === "create" ? (
          <Button size="sm">
            <Plus className="size-4" aria-hidden />
            {t("settings.departments.add")}
          </Button>
        ) : (
          <Button variant="ghost" size="icon" aria-label={`${t("common.rename")}: ${department?.name}`}>
            <Pencil className="size-4" />
          </Button>
        )}
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} noValidate className="space-y-5">
          <DialogHeader>
            <DialogTitle>{t(mode === "create" ? "settings.departments.add" : "settings.departments.renameTitle")}</DialogTitle>
          </DialogHeader>
          <FormField id="department-name" label={t("settings.departments.name")} error={error}>
            <Input
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={t("settings.departments.namePlaceholder")}
              autoFocus
              {...fieldA11y("department-name", error)}
            />
          </FormField>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={mutation.isPending}>
              {mutation.isPending ? t("common.saving") : t(mode === "create" ? "common.create" : "common.save")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
