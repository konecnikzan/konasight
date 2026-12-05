"use client";

import { useTranslations } from "next-intl";

import { SelectItem } from "@/components/ui/select";
import type { Role } from "@/lib/api/types";

export function RoleSelectItems({ roles }: { roles: Role[] }) {
  const t = useTranslations("roles");
  return (
    <>
      {roles.map((role) => (
        <SelectItem key={role} value={role}>
          {t(role)}
        </SelectItem>
      ))}
    </>
  );
}
