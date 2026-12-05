"use client";

import { useTranslations } from "next-intl";

import { Badge } from "@/components/ui/badge";
import type { ApprovalStatus } from "@/lib/api/types";
import { cn } from "cn";

// Muted, consistent tones: colour supports the label, it never replaces it.
const TONE: Record<ApprovalStatus, string> = {
  discovered: "border-border bg-muted text-muted-foreground",
  needs_review: "border-amber-300 bg-amber-50 text-amber-900",
  approved: "border-emerald-300 bg-emerald-50 text-emerald-900",
  approved_with_restrictions: "border-emerald-300 bg-background text-emerald-900",
  restricted: "border-orange-300 bg-orange-50 text-orange-900",
  blocked: "border-red-300 bg-red-50 text-red-900",
};

export function ApprovalBadge({ status, className }: { status: ApprovalStatus; className?: string }) {
  const t = useTranslations("inventory.approval");
  return (
    <Badge variant="outline" className={cn("font-medium", TONE[status], className)}>
      {t(status)}
    </Badge>
  );
}
