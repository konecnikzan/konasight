import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import type { Integration, Permission } from "@/lib/api/types";

import { renderWithIntl } from "./render";

let permissions: Permission[] = [];
const startConnect = vi.fn();
const requestSync = vi.fn();

vi.mock("@/lib/auth-client", () => ({ authClient: {} }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
  useRouter: () => ({ replace: vi.fn() }),
}));
vi.mock("@/features/organizations/active-organization", () => ({
  useActiveOrganization: () => ({ organizationId: "o1", can: (p: Permission) => permissions.includes(p) }),
}));
vi.mock("@/features/integrations/api", () => ({
  useStartConnect: () => ({ mutate: startConnect, isPending: false, isSuccess: false }),
  useRequestSync: () => ({ mutate: requestSync, isPending: false }),
  useDisconnect: () => ({ mutate: vi.fn(), isPending: false }),
  useSyncRuns: () => ({
    data: [
      {
        id: "r1",
        trigger: "manual",
        status: "failed",
        created_at: "2026-12-01T10:00:00Z",
        started_at: "2026-12-01T10:00:00Z",
        finished_at: "2026-12-01T10:01:00Z",
        stats: {},
        error_code: "permission_missing",
        requested_by: null,
      },
    ],
  }),
}));

import { EntraCard, SyncErrorText } from "@/features/integrations/integrations-page";

const base: Integration = {
  provider: "microsoft_entra",
  configured: true,
  status: "not_connected",
  tenant_id: null,
  connected_at: null,
  connected_by: null,
  last_sync_at: null,
  last_success_at: null,
  last_error_code: null,
  latest_run: null,
  permissions: ["Application.Read.All"],
};

describe("EntraCard", () => {
  beforeEach(() => {
    permissions = ["integrations:read", "integrations:manage"];
    startConnect.mockReset();
    requestSync.mockReset();
  });

  it("explains what is read and offers to connect", async () => {
    renderWithIntl(<EntraCard integration={base} />);
    expect(screen.getByText("Application.Read.All")).toBeInTheDocument();
    expect(screen.getByText(/Sign-in activity/)).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Connect Microsoft Entra" }));
    expect(startConnect).toHaveBeenCalled();
  });

  it("does not offer to connect without integrations:manage", () => {
    permissions = ["integrations:read"];
    renderWithIntl(<EntraCard integration={base} />);
    expect(screen.queryByRole("button", { name: "Connect Microsoft Entra" })).not.toBeInTheDocument();
  });

  it("says when the server is not configured and hides the connect button", () => {
    renderWithIntl(<EntraCard integration={{ ...base, configured: false }} />);
    expect(screen.getByText(/not set up on this KonaSight server/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Connect Microsoft Entra" })).not.toBeInTheDocument();
  });

  it("shows the error, history and sync action when connected", async () => {
    renderWithIntl(
      <EntraCard
        integration={{ ...base, status: "error", tenant_id: "tenant-1", last_error_code: "authorization_failed" }}
      />,
    );
    expect(screen.getByText("tenant-1")).toBeInTheDocument();
    expect(screen.getByText(/can no longer get access/)).toBeInTheDocument();
    expect(screen.getByText(/Application.Read.All permission is missing/)).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Sync now" }));
    expect(requestSync).toHaveBeenCalled();
  });

  it("disables sync while a run is in progress", () => {
    const run = { ...base.latest_run, id: "r2", status: "running" } as Integration["latest_run"];
    renderWithIntl(<EntraCard integration={{ ...base, status: "connected", tenant_id: "t", latest_run: run }} />);
    expect(screen.getByRole("button", { name: "Synchronizing…" })).toBeDisabled();
  });
});

describe("SyncErrorText", () => {
  it("falls back for unknown codes", () => {
    renderWithIntl(<SyncErrorText code="something_new" />);
    expect(screen.getByText("The synchronization failed (something_new).")).toBeInTheDocument();
  });
});
