import type { AppLocale } from "@/i18n/routing";

/** Mirrors the FastAPI response schemas (backend/app/schemas). */

export type Role = "owner" | "admin" | "security_manager" | "department_manager" | "employee" | "auditor";

export const ROLES: Role[] = [
  "owner",
  "admin",
  "security_manager",
  "department_manager",
  "employee",
  "auditor",
];

export type Locale = AppLocale;

export type Permission =
  | "org:read"
  | "org:update"
  | "members:read"
  | "members:invite"
  | "members:update"
  | "members:remove"
  | "departments:manage"
  | "inventory:read"
  | "inventory:manage"
  | "integrations:read"
  | "integrations:manage";

export interface Page<T> {
  items: T[];
  total: number;
  limit: number;
  offset: number;
}

export interface MembershipSummary {
  organization_id: string;
  organization_name: string;
  organization_slug: string;
  role: Role;
}

export interface Me {
  id: string;
  email: string;
  display_name: string | null;
  locale: Locale | null;
  memberships: MembershipSummary[];
}

export interface Organization {
  id: string;
  name: string;
  slug: string;
  default_locale: Locale;
  created_at: string;
}

export interface CurrentOrganization extends Organization {
  role: Role;
  permissions: Permission[];
}

export interface DepartmentRef {
  id: string;
  name: string;
}

export interface Department extends DepartmentRef {
  member_count: number;
  created_at: string;
}

export interface Member {
  id: string;
  role: Role;
  user: { id: string; email: string; display_name: string | null };
  department: DepartmentRef | null;
  created_at: string;
}

export interface Invitation {
  id: string;
  email: string;
  role: Role;
  department: DepartmentRef | null;
  expires_at: string;
  created_at: string;
  is_expired: boolean;
}

export interface InvitationCreated extends Invitation {
  email_sent: boolean;
}

export interface InvitationAccepted {
  organization_id: string;
  organization_name: string;
  role: Role;
}

// --- AI inventory ----------------------------------------------------------------

export const AI_TOOL_CATEGORIES = [
  "general_assistant",
  "coding_assistant",
  "image_video_generation",
  "writing_productivity",
  "research",
  "meeting_assistant",
  "transcription",
  "saas_ai_feature",
  "automation_platform",
  "ai_agent",
  "other",
] as const;
export type AiToolCategory = (typeof AI_TOOL_CATEGORIES)[number];

export const AI_TOOL_TYPES = ["standalone", "embedded_feature", "internal", "agent_workflow"] as const;
export type AiToolType = (typeof AI_TOOL_TYPES)[number];

export const APPROVAL_STATUSES = [
  "discovered",
  "needs_review",
  "approved",
  "approved_with_restrictions",
  "restricted",
  "blocked",
] as const;
export type ApprovalStatus = (typeof APPROVAL_STATUSES)[number];

export type DiscoverySource = "manual" | "microsoft_entra";
export type ObservationType =
  | "manual_entry"
  | "application_discovered"
  | "application_authorized"
  | "application_assigned"
  | "activity_observed";
export type Confidence = "high" | "medium" | "low";

export interface UserRef {
  id: string;
  email: string;
  display_name: string | null;
}

export interface CatalogEntry {
  key: string;
  name: string;
  vendor: string;
  category: AiToolCategory;
  tool_type: AiToolType;
  website: string;
  domains: string[];
}

export interface AiToolListItem {
  id: string;
  name: string;
  vendor: string | null;
  category: AiToolCategory;
  tool_type: AiToolType;
  approval_status: ApprovalStatus;
  department: DepartmentRef | null;
  sources: DiscoverySource[];
  observation_count: number;
  first_observed_at: string | null;
  last_observed_at: string | null;
  archived_at: string | null;
  created_at: string;
}

export interface AiToolAlias {
  id: string;
  kind: "name" | "domain";
  value: string;
  display_value: string;
  source: "tool" | "catalog" | "manual";
}

export interface AiTool extends AiToolListItem {
  description: string | null;
  website: string | null;
  catalog_key: string | null;
  business_purpose: string | null;
  notes: string | null;
  owner: UserRef | null;
  aliases: AiToolAlias[];
  updated_at: string;
}

export interface Observation {
  id: string;
  source: DiscoverySource;
  observation_type: ObservationType;
  confidence: Confidence;
  observed_at: string;
  external_id: string | null;
  subject_user: UserRef | null;
  recorded_by: UserRef | null;
  evidence: Record<string, unknown>;
}

export interface InventorySummary {
  total: number;
  by_approval_status: Partial<Record<ApprovalStatus, number>>;
  by_category: Partial<Record<AiToolCategory, number>>;
  added_last_30_days: number;
  recent: AiToolListItem[];
}

/** Body of a 409 duplicate_tool / possible_duplicate error. */
export interface DuplicateMatch {
  id: string;
  name: string;
  reason: "name" | "domain" | "similar_name";
  archived: boolean;
}

// --- Discovery integrations ------------------------------------------------------

export type IntegrationProvider = "microsoft_entra";
export type ConnectionStatus = "not_connected" | "pending" | "connected" | "error" | "disconnected";
export type SyncStatus = "queued" | "running" | "succeeded" | "failed";
export type SyncTrigger = "initial" | "manual" | "scheduled";

export interface SyncStats {
  applications_scanned?: number;
  ai_applications?: number;
  tools_created?: number;
  observations_recorded?: number;
  pending_review?: number;
}

export interface SyncRun {
  id: string;
  trigger: SyncTrigger;
  status: SyncStatus;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  stats: SyncStats;
  error_code: string | null;
  requested_by: UserRef | null;
}

export interface Integration {
  provider: IntegrationProvider;
  configured: boolean;
  status: ConnectionStatus;
  tenant_id: string | null;
  connected_at: string | null;
  connected_by: UserRef | null;
  last_sync_at: string | null;
  last_success_at: string | null;
  last_error_code: string | null;
  latest_run: SyncRun | null;
  permissions: string[];
}

export interface ConnectCallbackResult {
  next_url: string | null;
  integration: Integration | null;
}

export const DISCOVERED_APP_STATUSES = ["pending_review", "matched", "linked", "ignored"] as const;
export type DiscoveredAppStatus = (typeof DISCOVERED_APP_STATUSES)[number];
export type DiscoveredAppReason =
  | "tool_domain"
  | "tool_name"
  | "catalog_domain"
  | "catalog_name"
  | "similar_name"
  | "ai_keyword"
  | "ambiguous";

export interface ToolRef {
  id: string;
  name: string;
  archived: boolean;
}

export interface AppSignals {
  enabled?: boolean;
  assignment_required?: boolean | null;
  assigned_users?: number;
  assigned_groups?: number;
  assignments_truncated?: boolean;
  application_permissions?: string[];
}

export interface DiscoveredApplication {
  id: string;
  provider: IntegrationProvider;
  name: string;
  publisher: string | null;
  app_id: string | null;
  domains: string[];
  reason: DiscoveredAppReason;
  status: DiscoveredAppStatus;
  tool: ToolRef | null;
  suggested_tools: ToolRef[];
  suggested_catalog: { key: string; name: string; vendor: string; category: AiToolCategory }[];
  signals: AppSignals;
  first_seen_at: string;
  last_seen_at: string;
  removed_at: string | null;
  resolved_at: string | null;
}
