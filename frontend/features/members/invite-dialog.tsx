"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { UserPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { FormError } from "@/features/auth/auth-card";
import { useDepartments } from "@/features/departments/api";
import { useErrorMessage } from "@/hooks/use-error-message";
import type { Role } from "@/lib/api/types";

import { useCreateInvitation } from "./api";
import { RoleSelectItems } from "./role-select";

const NO_DEPARTMENT = "__none__";

export function InviteDialog({ orgId, assignableRoles }: { orgId: string; assignableRoles: Role[] }) {
  const t = useTranslations();
  const [open, setOpen] = useState(false);
  const create = useCreateInvitation(orgId);
  const departments = useDepartments(orgId);
  const errorMessage = useErrorMessage();

  const schema = z.object({
    email: z.email(t("validation.email")),
    role: z.enum(assignableRoles as [Role, ...Role[]]),
    department: z.string(),
  });
  type Values = z.infer<typeof schema>;
  const form = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { email: "", role: "employee", department: NO_DEPARTMENT },
  });
  const { errors } = form.formState;
  const selectedRole = useWatch({ control: form.control, name: "role" });

  const onSubmit = form.handleSubmit((values) =>
    create.mutate(
      {
        email: values.email,
        role: values.role,
        department_id: values.department === NO_DEPARTMENT ? null : values.department,
      },
      {
        onSuccess: (invitation) => {
          if (invitation.email_sent) toast.success(t("settings.members.invited", { email: invitation.email }));
          else toast.warning(t("settings.members.inviteEmailFailed"));
          form.reset();
          setOpen(false);
        },
      },
    ),
  );

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) create.reset();
      }}
    >
      <DialogTrigger asChild>
        <Button size="sm">
          <UserPlus className="size-4" aria-hidden />
          {t("settings.members.invite")}
        </Button>
      </DialogTrigger>
      <DialogContent>
        <form onSubmit={onSubmit} noValidate className="space-y-5">
          <DialogHeader>
            <DialogTitle>{t("settings.members.inviteTitle")}</DialogTitle>
            <DialogDescription>{t("settings.members.inviteDescription")}</DialogDescription>
          </DialogHeader>
          <FormError message={create.error ? errorMessage(create.error) : null} />
          <FormField id="invite-email" label={t("settings.members.email")} error={errors.email?.message}>
            <Input type="email" autoComplete="off" {...fieldA11y("invite-email", errors.email?.message)} {...form.register("email")} />
          </FormField>
          <FormField
            id="invite-role"
            label={t("settings.members.role")}
            hint={t(`roleDescriptions.${selectedRole}`)}
          >
            <Controller
              control={form.control}
              name="role"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="invite-role" className="w-full" aria-describedby="invite-role-hint">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <RoleSelectItems roles={assignableRoles} />
                  </SelectContent>
                </Select>
              )}
            />
          </FormField>
          <FormField id="invite-department" label={t("settings.members.department")}>
            <Controller
              control={form.control}
              name="department"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger id="invite-department" className="w-full">
                    <SelectValue />
                  </SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NO_DEPARTMENT}>{t("settings.members.noDepartment")}</SelectItem>
                    {departments.data?.items.map((d) => (
                      <SelectItem key={d.id} value={d.id}>{d.name}</SelectItem>
                    ))}
                  </SelectContent>
                </Select>
              )}
            />
          </FormField>
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              {t("common.cancel")}
            </Button>
            <Button type="submit" disabled={create.isPending}>
              {create.isPending ? t("common.saving") : t("settings.members.sendInvite")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
