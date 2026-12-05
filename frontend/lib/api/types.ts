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
  | "inventory:manage";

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

export type DiscoverySource = "manual";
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
