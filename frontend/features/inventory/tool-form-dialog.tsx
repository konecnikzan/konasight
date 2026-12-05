"use client";

import { zodResolver } from "@hookform/resolvers/zod";
import { AlertTriangle, Search, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useDeferredValue, useEffect, useRef, useState, type ReactNode } from "react";
import { Controller, useForm, type Control } from "react-hook-form";
import { toast } from "sonner";
import { z } from "zod";

import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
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
import { Textarea } from "@/components/ui/textarea";
import { FormField, fieldA11y } from "@/components/shared/form-field";
import { useDepartments } from "@/features/departments/api";
import { useMembers } from "@/features/members/api";
import { useActiveOrganization } from "@/features/organizations/active-organization";
import { useErrorMessage } from "@/hooks/use-error-message";
import { Link, useRouter } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/client";
import {
  AI_TOOL_CATEGORIES,
  AI_TOOL_TYPES,
  APPROVAL_STATUSES,
  type AiTool,
  type CatalogEntry,
  type DuplicateMatch,
} from "@/lib/api/types";

import { useCatalogSearch, useCreateAiTool, useUpdateAiTool, type ToolInput } from "./api";

const NONE = "__none__";

function useSchema() {
  const t = useTranslations("validation");
  const text = (max: number) => z.string().trim().max(max, t("maxLength", { max }));
  return z.object({
    name: text(200).min(1, t("required")),
    vendor: text(200),
    website: text(500),
    category: z.enum(AI_TOOL_CATEGORIES),
    tool_type: z.enum(AI_TOOL_TYPES),
    approval_status: z.enum(APPROVAL_STATUSES),
    department_id: z.string(),
    owner_user_id: z.string(),
    description: text(4000),
    business_purpose: text(4000),
    notes: text(4000),
  });
}
type Values = z.infer<ReturnType<typeof useSchema>>;

function defaults(tool?: AiTool): Values {
  return {
    name: tool?.name ?? "",
    vendor: tool?.vendor ?? "",
    website: tool?.website ?? "",
    category: tool?.category ?? "general_assistant",
    tool_type: tool?.tool_type ?? "standalone",
    approval_status: tool?.approval_status ?? "needs_review",
    department_id: tool?.department?.id ?? NONE,
    owner_user_id: tool?.owner?.id ?? NONE,
    description: tool?.description ?? "",
    business_purpose: tool?.business_purpose ?? "",
    notes: tool?.notes ?? "",
  };
}

/** Form values to API input: empty text and "none" selections become null. */
function toInput(values: Values): ToolInput {
  const orNull = (v: string) => (v.trim() === "" || v === NONE ? null : v.trim());
  return {
    name: values.name.trim(),
    vendor: orNull(values.vendor),
    website: orNull(values.website),
    category: values.category,
    tool_type: values.tool_type,
    approval_status: values.approval_status,
    department_id: orNull(values.department_id),
    owner_user_id: orNull(values.owner_user_id),
    description: orNull(values.description),
    business_purpose: orNull(values.business_purpose),
    notes: orNull(values.notes),
  };
}

type Duplicates = { kind: "duplicate" | "similar"; matches: DuplicateMatch[] };

function duplicatesFrom(error: unknown): Duplicates | null {
  if (!(error instanceof ApiError)) return null;
  if (error.code !== "duplicate_tool" && error.code !== "possible_duplicate") return null;
  const matches = (error.details.matches as DuplicateMatch[] | undefined) ?? [];
  return { kind: error.code === "duplicate_tool" ? "duplicate" : "similar", matches };
}

export function ToolFormDialog({ tool, trigger }: { tool?: AiTool; trigger: ReactNode }) {
  const t = useTranslations("inventory.form");
  const tc = useTranslations("common");
  const { organizationId } = useActiveOrganization();
  const router = useRouter();
  const errorMessage = useErrorMessage();
  const create = useCreateAiTool(organizationId);
  const update = useUpdateAiTool(organizationId, tool?.id ?? "");
  const [open, setOpen] = useState(false);
  const [catalogEntry, setCatalogEntry] = useState<CatalogEntry | null>(null);
  const [duplicates, setDuplicates] = useState<Duplicates | null>(null);

  const schema = useSchema();
  const form = useForm<Values>({ resolver: zodResolver(schema), defaultValues: defaults(tool) });
  const { errors } = form.formState;
  const pending = create.isPending || update.isPending;

  const reset = () => {
    form.reset(defaults(tool));
    setCatalogEntry(null);
    setDuplicates(null);
  };

  const applyCatalog = (entry: CatalogEntry) => {
    setCatalogEntry(entry);
    setDuplicates(null);
    const opts = { shouldDirty: true, shouldValidate: true };
    form.setValue("name", entry.name, opts);
    form.setValue("vendor", entry.vendor, opts);
    form.setValue("website", entry.website, opts);
    form.setValue("category", entry.category, opts);
    form.setValue("tool_type", entry.tool_type, opts);
  };

  const onError = (error: unknown) => {
    const found = duplicatesFrom(error);
    if (found) setDuplicates(found);
    else toast.error(errorMessage(error));
  };

  const submit = (allowSimilar: boolean) =>
    form.handleSubmit((values) => {
      setDuplicates(null);
      const input = toInput(values);
      if (!tool) {
        create.mutate(
          { ...input, catalog_key: catalogEntry?.key ?? null, allow_similar: allowSimilar },
          {
            onSuccess: (created) => {
              toast.success(t("created", { name: created.name }));
              setOpen(false);
              reset();
              router.push(`/inventory/${created.id}`);
            },
            onError,
          },
        );
        return;
      }
      // Send only what changed, so the audit trail lists exactly the edited fields.
      const saved = toInput(defaults(tool));
      const changed = Object.fromEntries(
        (Object.keys(input) as (keyof ToolInput)[])
          .filter((key) => input[key] !== saved[key])
          .map((key) => [key, input[key]]),
      ) as Partial<ToolInput>;
      if (Object.keys(changed).length === 0) return setOpen(false);
      update.mutate(changed, {
        onSuccess: (saved) => {
          toast.success(t("updated"));
          form.reset(defaults(saved));
          setOpen(false);
        },
        onError,
      });
    });

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next);
        if (!next) reset();
      }}
    >
      <DialogTrigger asChild>{trigger}</DialogTrigger>
      <DialogContent className="max-h-[90svh] overflow-y-auto sm:max-w-2xl">
        <DialogHeader>
          <DialogTitle>{tool ? t("editTitle", { name: tool.name }) : t("createTitle")}</DialogTitle>
          <DialogDescription className="sr-only">{tool ? t("editTitle", { name: tool.name }) : t("createTitle")}</DialogDescription>
        </DialogHeader>
        <form onSubmit={submit(false)} noValidate className="space-y-5">
          {!tool ? (
            <CatalogPicker
              orgId={organizationId}
              selected={catalogEntry}
              onSelect={applyCatalog}
              onClear={() => setCatalogEntry(null)}
            />
          ) : null}

          <div className="grid gap-4 sm:grid-cols-2">
            <FormField id="tool-name" label={t("name")} error={errors.name?.message}>
              <Input {...fieldA11y("tool-name", errors.name?.message)} {...form.register("name")} />
            </FormField>
            <FormField id="tool-vendor" label={t("vendor")} error={errors.vendor?.message}>
              <Input {...fieldA11y("tool-vendor", errors.vendor?.message)} {...form.register("vendor")} />
            </FormField>
            <FormField id="tool-website" label={t("website")} error={errors.website?.message}>
              <Input
                type="url"
                inputMode="url"
                placeholder={t("websitePlaceholder")}
                {...fieldA11y("tool-website", errors.website?.message)}
                {...form.register("website")}
              />
            </FormField>
            <EnumSelect control={form.control} name="approval_status" label={t("approvalStatus")} values={APPROVAL_STATUSES} labelKey="approval" />
            <EnumSelect control={form.control} name="category" label={t("category")} values={AI_TOOL_CATEGORIES} labelKey="category" />
            <EnumSelect control={form.control} name="tool_type" label={t("toolType")} values={AI_TOOL_TYPES} labelKey="toolType" />
            <DepartmentSelect control={form.control} orgId={organizationId} />
            <OwnerSelect control={form.control} orgId={organizationId} />
          </div>

          <FormField id="tool-purpose" label={`${t("businessPurpose")} (${t("optional")})`} error={errors.business_purpose?.message}>
            <Textarea rows={2} {...fieldA11y("tool-purpose", errors.business_purpose?.message)} {...form.register("business_purpose")} />
          </FormField>
          <FormField id="tool-description" label={`${t("description")} (${t("optional")})`} error={errors.description?.message}>
            <Textarea rows={2} {...fieldA11y("tool-description", errors.description?.message)} {...form.register("description")} />
          </FormField>
          <FormField id="tool-notes" label={`${t("notes")} (${t("optional")})`} error={errors.notes?.message}>
            <Textarea rows={2} {...fieldA11y("tool-notes", errors.notes?.message)} {...form.register("notes")} />
          </FormField>

          {duplicates ? <DuplicateNotice duplicates={duplicates} onNavigate={() => setOpen(false)} /> : null}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => setOpen(false)}>
              {tc("cancel")}
            </Button>
            {duplicates?.kind === "similar" ? (
              <Button type="button" variant="secondary" disabled={pending} onClick={submit(true)}>
                {t("createAnyway")}
              </Button>
            ) : null}
            <Button type="submit" disabled={pending}>
              {pending ? tc("saving") : tool ? t("submitEdit") : t("submitCreate")}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

function CatalogPicker({
  orgId,
  selected,
  onSelect,
  onClear,
}: {
  orgId: string;
  selected: CatalogEntry | null;
  onSelect: (entry: CatalogEntry) => void;
  onClear: () => void;
}) {
  const t = useTranslations("inventory");
  const [query, setQuery] = useState("");
  const deferred = useDeferredValue(query.trim());
  const results = useCatalogSearch(orgId, deferred, deferred.length > 0 && !selected);

  if (selected) {
    return (
      <div className="flex items-center justify-between gap-3 rounded-md border bg-muted/40 px-3 py-2 text-sm">
        <span>{t("form.catalogSelected", { name: selected.name, vendor: selected.vendor })}</span>
        <Button type="button" variant="ghost" size="sm" onClick={onClear}>
          <X className="size-3.5" aria-hidden />
          {t("form.catalogClear")}
        </Button>
      </div>
    );
  }

  return (
    <FormField id="catalog-search" label={t("form.catalogLabel")} hint={t("form.catalogHint")}>
      <div className="relative">
        <Search className="pointer-events-none absolute top-2.5 left-3 size-4 text-muted-foreground" aria-hidden />
        <Input
          id="catalog-search"
          className="pl-9"
          placeholder={t("form.catalogPlaceholder")}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-describedby="catalog-search-hint"
          autoComplete="off"
        />
      </div>
      {results.data?.length ? (
        <ul className="mt-1 divide-y rounded-md border" aria-label={t("form.catalogLabel")}>
          {results.data.map((entry) => (
            <li key={entry.key}>
              <button
                type="button"
                className="flex w-full items-center justify-between gap-3 px-3 py-2 text-left text-sm hover:bg-accent focus-visible:bg-accent focus-visible:outline-none"
                onClick={() => {
                  onSelect(entry);
                  setQuery("");
                }}
              >
                <span className="font-medium">{entry.name}</span>
                <span className="text-xs text-muted-foreground">
                  {entry.vendor} · {t(`category.${entry.category}`)}
                </span>
              </button>
            </li>
          ))}
        </ul>
      ) : null}
    </FormField>
  );
}

function DuplicateNotice({ duplicates, onNavigate }: { duplicates: Duplicates; onNavigate: () => void }) {
  const t = useTranslations("inventory.form");
  const isExact = duplicates.kind === "duplicate";
  const ref = useRef<HTMLDivElement>(null);
  // The dialog scrolls; bring the notice into view next to the submit buttons.
  useEffect(() => ref.current?.scrollIntoView?.({ block: "nearest" }), [duplicates]);
  return (
    <Alert ref={ref} variant={isExact ? "destructive" : "default"}>
      <AlertTriangle aria-hidden />
      <AlertTitle>{isExact ? t("duplicateTitle") : t("similarTitle")}</AlertTitle>
      <AlertDescription>
        <p>{isExact ? t("duplicateBody") : t("similarBody")}</p>
        <ul className="mt-2 space-y-1">
          {duplicates.matches.map((match) => (
            <li key={match.id} className="flex flex-wrap items-center gap-x-2">
              <Link href={`/inventory/${match.id}`} onClick={onNavigate} className="font-medium text-foreground underline underline-offset-4">
                {match.name}
              </Link>
              <span className="text-xs">
                {t(`matchReason.${match.reason}`)}
                {match.archived ? ` · ${t("matchArchived")}` : ""}
              </span>
            </li>
          ))}
        </ul>
      </AlertDescription>
    </Alert>
  );
}

type EnumField = "approval_status" | "category" | "tool_type";

function EnumSelect<T extends string>({
  control,
  name,
  label,
  values,
  labelKey,
}: {
  control: Control<Values>;
  name: EnumField;
  label: string;
  values: readonly T[];
  labelKey: "approval" | "category" | "toolType";
}) {
  const t = useTranslations("inventory");
  const id = `tool-${name}`;
  return (
    <FormField id={id} label={label}>
      <Controller
        control={control}
        name={name}
        render={({ field }) => (
          <Select value={field.value} onValueChange={field.onChange}>
            <SelectTrigger id={id} className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {values.map((value) => (
                <SelectItem key={value} value={value}>
                  {t(`${labelKey}.${value}` as Parameters<typeof t>[0])}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      />
    </FormField>
  );
}

function DepartmentSelect({ control, orgId }: { control: Control<Values>; orgId: string }) {
  const t = useTranslations("inventory.form");
  const departments = useDepartments(orgId);
  return (
    <FormField id="tool-department" label={t("department")}>
      <Controller
        control={control}
        name="department_id"
        render={({ field }) => (
          <Select value={field.value} onValueChange={field.onChange}>
            <SelectTrigger id="tool-department" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>{t("noDepartment")}</SelectItem>
              {departments.data?.items.map((d) => (
                <SelectItem key={d.id} value={d.id}>
                  {d.name}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      />
    </FormField>
  );
}

function OwnerSelect({ control, orgId }: { control: Control<Values>; orgId: string }) {
  const t = useTranslations("inventory.form");
  const members = useMembers(orgId);
  return (
    <FormField id="tool-owner" label={t("owner")}>
      <Controller
        control={control}
        name="owner_user_id"
        render={({ field }) => (
          <Select value={field.value} onValueChange={field.onChange}>
            <SelectTrigger id="tool-owner" className="w-full">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value={NONE}>{t("noOwner")}</SelectItem>
              {members.data?.items.map((m) => (
                <SelectItem key={m.user.id} value={m.user.id}>
                  {m.user.display_name ?? m.user.email}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        )}
      />
    </FormField>
  );
}
