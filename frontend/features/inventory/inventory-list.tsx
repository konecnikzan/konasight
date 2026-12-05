"use client";

import { Boxes, Plus, Search } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useDeferredValue, useState } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { PageHeader } from "@/components/shared/page-header";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/shared/states";
import { useDepartments } from "@/features/departments/api";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { Link } from "@/i18n/navigation";
import { AI_TOOL_CATEGORIES, APPROVAL_STATUSES, type AiToolListItem } from "@/lib/api/types";
import { cn } from "cn";

import { PAGE_SIZE, useAiTools, type ToolFilters } from "./api";
import { ApprovalBadge } from "./approval-badge";
import { ToolFormDialog } from "./tool-form-dialog";

const ALL = "__all__";
const INITIAL: ToolFilters = { state: "active", sort: "name", offset: 0 };

export function InventoryList() {
  const t = useTranslations("inventory");
  const { organization, organizationId, can } = useActiveOrganization();
  const departments = useDepartments(organizationId);
  const [filters, setFilters] = useState<ToolFilters>(INITIAL);
  const [search, setSearch] = useState("");
  const q = useDeferredValue(search);
  const tools = useAiTools(organizationId, { ...filters, q });
  const canManage = can("inventory:manage");

  const update = (patch: Partial<ToolFilters>) => setFilters((f) => ({ ...f, ...patch, offset: 0 }));
  const filtered =
    Boolean(q.trim()) || Boolean(filters.category || filters.approvalStatus || filters.departmentId);
  const clear = () => {
    setSearch("");
    setFilters((f) => ({ ...INITIAL, state: f.state, sort: f.sort }));
  };

  const addButton = canManage ? (
    <ToolFormDialog
      trigger={
        <Button>
          <Plus className="size-4" aria-hidden />
          {t("add")}
        </Button>
      }
    />
  ) : null;

  const data = tools.data;
  const isEmptyInventory = data && data.total === 0 && !filtered && filters.state === "active";

  return (
    <>
      <PageHeader
        title={t("title")}
        description={t("description", { organization: organization?.name ?? "" })}
        actions={addButton}
      />

      {isEmptyInventory ? (
        <EmptyState icon={Boxes} title={t("emptyTitle")} description={t("emptyBody")} action={addButton} />
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center gap-2" role="search">
            <div className="relative min-w-56 flex-1">
              <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
              <Input
                type="search"
                className="pl-9"
                placeholder={t("searchPlaceholder")}
                aria-label={t("searchPlaceholder")}
                value={search}
                onChange={(e) => {
                  setSearch(e.target.value);
                  setFilters((f) => ({ ...f, offset: 0 }));
                }}
              />
            </div>
            <FilterSelect
              label={t("allCategories")}
              value={filters.category}
              onChange={(v) => update({ category: v as ToolFilters["category"] })}
              options={AI_TOOL_CATEGORIES.map((c) => ({ value: c, label: t(`category.${c}`) }))}
            />
            <FilterSelect
              label={t("allStatuses")}
              value={filters.approvalStatus}
              onChange={(v) => update({ approvalStatus: v as ToolFilters["approvalStatus"] })}
              options={APPROVAL_STATUSES.map((s) => ({ value: s, label: t(`approval.${s}`) }))}
            />
            {departments.data?.items.length ? (
              <FilterSelect
                label={t("allDepartments")}
                value={filters.departmentId}
                onChange={(v) => update({ departmentId: v })}
                options={departments.data.items.map((d) => ({ value: d.id, label: d.name }))}
              />
            ) : null}
            <Select value={filters.sort} onValueChange={(v) => update({ sort: v as ToolFilters["sort"] })}>
              <SelectTrigger className="w-44" aria-label={t("sortLabel")}>
                <SelectValue />
              </SelectTrigger>
              <SelectContent>
                {(["name", "last_observed", "created"] as const).map((s) => (
                  <SelectItem key={s} value={s}>
                    {t(`sort.${s}`)}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
            <StateToggle value={filters.state} onChange={(state) => update({ state })} />
          </div>

          {tools.isLoading ? (
            <TableSkeleton rows={6} />
          ) : tools.error ? (
            <ErrorState error={tools.error} onRetry={() => void tools.refetch()} />
          ) : !data?.items.length ? (
            <div className="rounded-lg border border-dashed px-6 py-10 text-center text-sm text-muted-foreground">
              <p>{filters.state === "archived" && !filtered ? t("noArchived") : t("noResults")}</p>
              {filtered ? (
                <Button variant="link" size="sm" onClick={clear}>
                  {t("clearFilters")}
                </Button>
              ) : null}
            </div>
          ) : (
            <>
              <ToolsTable tools={data.items} />
              <Pagination
                offset={filters.offset}
                total={data.total}
                onChange={(offset) => setFilters((f) => ({ ...f, offset }))}
              />
            </>
          )}
        </div>
      )}
    </>
  );
}

function FilterSelect({
  label,
  value,
  options,
  onChange,
}: {
  label: string;
  value: string | undefined;
  options: { value: string; label: string }[];
  onChange: (value: string | undefined) => void;
}) {
  return (
    <Select value={value ?? ALL} onValueChange={(v) => onChange(v === ALL ? undefined : v)}>
      <SelectTrigger className="w-48" aria-label={label}>
        <SelectValue />
      </SelectTrigger>
      <SelectContent>
        <SelectItem value={ALL}>{label}</SelectItem>
        {options.map((o) => (
          <SelectItem key={o.value} value={o.value}>
            {o.label}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

function StateToggle({
  value,
  onChange,
}: {
  value: ToolFilters["state"];
  onChange: (value: ToolFilters["state"]) => void;
}) {
  const t = useTranslations("inventory");
  return (
    <div className="inline-flex rounded-md border p-0.5" role="group">
      {(["active", "archived"] as const).map((state) => (
        <button
          key={state}
          type="button"
          aria-pressed={value === state}
          onClick={() => onChange(state)}
          className={cn(
            "rounded-[5px] px-3 py-1 text-sm transition-colors focus-visible:ring-[3px] focus-visible:ring-ring/50 focus-visible:outline-none",
            value === state ? "bg-muted font-medium text-foreground" : "text-muted-foreground hover:text-foreground",
          )}
        >
          {t(state)}
        </button>
      ))}
    </div>
  );
}

function ToolsTable({ tools }: { tools: AiToolListItem[] }) {
  const t = useTranslations("inventory");
  const format = useFormatter();
  return (
    <div className="rounded-lg border">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>{t("columnName")}</TableHead>
            <TableHead>{t("columnCategory")}</TableHead>
            <TableHead>{t("columnStatus")}</TableHead>
            <TableHead>{t("columnDepartment")}</TableHead>
            <TableHead>{t("columnEvidence")}</TableHead>
            <TableHead className="text-right">{t("columnLastObserved")}</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {tools.map((tool) => (
            <TableRow key={tool.id}>
              <TableCell>
                <Link href={`/inventory/${tool.id}`} className="font-medium hover:underline focus-visible:underline">
                  {tool.name}
                </Link>
                {tool.vendor ? <p className="text-xs text-muted-foreground">{tool.vendor}</p> : null}
              </TableCell>
              <TableCell className="text-sm text-muted-foreground">{t(`category.${tool.category}`)}</TableCell>
              <TableCell>
                <ApprovalBadge status={tool.approval_status} />
              </TableCell>
              <TableCell className="text-sm text-muted-foreground">{tool.department?.name ?? "—"}</TableCell>
              <TableCell className="text-sm text-muted-foreground">
                {tool.sources.map((s) => t(`source.${s}`)).join(", ")}
                <span className="block text-xs">{t("evidenceCount", { count: tool.observation_count })}</span>
              </TableCell>
              <TableCell className="text-right text-sm text-muted-foreground tabular-nums">
                {tool.last_observed_at ? format.dateTime(new Date(tool.last_observed_at), "short") : "—"}
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function Pagination({ offset, total, onChange }: { offset: number; total: number; onChange: (offset: number) => void }) {
  const t = useTranslations("inventory");
  if (total <= PAGE_SIZE) return null;
  const to = Math.min(offset + PAGE_SIZE, total);
  return (
    <div className="flex items-center justify-between text-sm text-muted-foreground">
      <span className="tabular-nums">{t("pagination", { from: offset + 1, to, total })}</span>
      <div className="flex gap-2">
        <Button variant="outline" size="sm" disabled={offset === 0} onClick={() => onChange(Math.max(0, offset - PAGE_SIZE))}>
          {t("previous")}
        </Button>
        <Button variant="outline" size="sm" disabled={to >= total} onClick={() => onChange(offset + PAGE_SIZE)}>
          {t("next")}
        </Button>
      </div>
    </div>
  );
}
