import { screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Permission } from "@/lib/api/types";

import { renderWithIntl } from "./render";

let permissions: Permission[] = [];

vi.mock("@/lib/auth-client", () => ({ authClient: { signOut: vi.fn() } }));
vi.mock("@tanstack/react-query", () => ({ useQueryClient: () => ({ clear: vi.fn() }) }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children, ...rest }: { href: string; children: ReactNode }) => (
    <a href={href} {...rest}>{children}</a>
  ),
  usePathname: () => "/settings/organization",
  useRouter: () => ({ replace: vi.fn() }),
}));
vi.mock("@/features/organizations/active-organization", () => ({
  useActiveOrganization: () => ({
    me: {
      id: "u1",
      email: "ana@example.com",
      display_name: "Ana Novak",
      locale: null,
      memberships: [{ organization_id: "o1", organization_name: "Acme Inc.", organization_slug: "acme", role: "employee" }],
    },
    organizationId: "o1",
    switchOrganization: vi.fn(),
    can: (p: Permission) => permissions.includes(p),
  }),
}));

import { Sidebar } from "@/components/layout/sidebar";

describe("Sidebar", () => {
  beforeEach(() => {
    permissions = ["org:read"];
  });

  it("hides member management without members:read", () => {
    renderWithIntl(<Sidebar />);
    expect(screen.queryByRole("link", { name: "Users and roles" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Departments" })).toBeInTheDocument();
  });

  it("shows member management with members:read", () => {
    permissions = ["org:read", "members:read"];
    renderWithIntl(<Sidebar />);
    expect(screen.getByRole("link", { name: "Users and roles" })).toBeInTheDocument();
  });

  it("marks the current page and shows the organization", () => {
    renderWithIntl(<Sidebar />);
    expect(screen.getByRole("link", { name: "Organization" })).toHaveAttribute("aria-current", "page");
    expect(screen.getByText("Acme Inc.")).toBeInTheDocument();
    expect(screen.getByText("Employee")).toBeInTheDocument();
  });

  it("hides the AI discovery section without inventory:read", () => {
    renderWithIntl(<Sidebar />);
    expect(screen.queryByText("AI discovery")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "AI inventory" })).not.toBeInTheDocument();
  });

  it("shows the AI inventory with inventory:read", () => {
    permissions = ["org:read", "inventory:read"];
    renderWithIntl(<Sidebar />);
    expect(screen.getByText("AI discovery")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "AI inventory" })).toHaveAttribute("href", "/inventory");
  });

  it("shows review and integrations only with their permissions", () => {
    permissions = ["org:read", "inventory:read"];
    const { unmount } = renderWithIntl(<Sidebar />);
    expect(screen.getByRole("link", { name: "Discovery review" })).toHaveAttribute("href", "/discovery/review");
    expect(screen.queryByRole("link", { name: "Integrations" })).not.toBeInTheDocument();
    unmount();
    permissions = ["org:read", "inventory:read", "integrations:read"];
    renderWithIntl(<Sidebar />);
    expect(screen.getByRole("link", { name: "Integrations" })).toHaveAttribute("href", "/integrations");
  });
});
