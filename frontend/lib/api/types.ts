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
  | "departments:manage";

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
