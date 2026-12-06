import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { readCallbackParams } from "@/features/integrations/entra-callback";
import { ApiError } from "@/lib/api/client";
import type { DiscoveredApplication } from "@/lib/api/types";

import { renderWithIntl } from "./render";

const ignore = vi.fn();
const create = vi.fn();

vi.mock("@/lib/auth-client", () => ({ authClient: {} }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
  useRouter: () => ({ replace: vi.fn() }),
}));
vi.mock("@/features/organizations/active-organization", () => ({
  useActiveOrganization: () => ({ organizationId: "o1", can: () => true }),
}));
vi.mock("@/features/discovery/api", () => ({
  useIgnoreApp: () => ({ mutate: ignore, isPending: false }),
  useReopenApp: () => ({ mutate: vi.fn(), isPending: false }),
  useLinkApp: () => ({ mutate: vi.fn(), isPending: false }),
  useCreateToolFromApp: () => ({ mutate: create, isPending: false }),
  useToolOptions: () => ({ data: { items: [] } }),
  useDiscoveredApps: () => ({ data: { items: [] } }),
}));

import { AppRow } from "@/features/discovery/review-queue";

const app: DiscoveredApplication = {
  id: "a1",
  provider: "microsoft_entra",
  name: "Contoso AI Notes",
  publisher: "Contoso",
  app_id: "x",
  domains: ["notes.contoso.example"],
  reason: "ai_keyword",
  status: "pending_review",
  tool: null,
  suggested_tools: [],
  suggested_catalog: [],
  signals: { assigned_users: 3, assigned_groups: 1, application_permissions: ["Microsoft Graph: Files.Read.All"] },
  first_seen_at: "2026-12-01T10:00:00Z",
  last_seen_at: "2026-12-01T10:00:00Z",
  removed_at: null,
  resolved_at: null,
};

describe("AppRow", () => {
  beforeEach(() => {
    ignore.mockReset();
    create.mockReset();
  });

  it("shows the evidence summary and reason", () => {
    renderWithIntl(<AppRow app={app} canManage />);
    expect(screen.getByText("Name suggests an AI application")).toBeInTheDocument();
    expect(screen.getByText(/Assigned to 3 users and 1 group/)).toBeInTheDocument();
    expect(screen.getByText(/1 application permission/)).toBeInTheDocument();
  });

  it("ignores an application", async () => {
    renderWithIntl(<AppRow app={app} canManage />);
    await userEvent.setup().click(screen.getByRole("button", { name: "Ignore" }));
    expect(ignore).toHaveBeenCalledWith({ id: "a1" }, expect.anything());
  });

  it("asks before adding a possible duplicate, then adds anyway", async () => {
    create.mockImplementationOnce((_v, options: { onError: (e: unknown) => void }) =>
      options.onError(new ApiError(409, "possible_duplicate", "x", { matches: [{ name: "Contoso Notes" }] })),
    );
    const user = userEvent.setup();
    renderWithIntl(<AppRow app={app} canManage />);
    await user.click(screen.getByRole("button", { name: "Add to inventory" }));
    expect(await screen.findByText("Contoso Notes")).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Add anyway" }));
    expect(create).toHaveBeenLastCalledWith({ id: "a1", body: { allow_similar: true } }, expect.anything());
  });

  it("hides actions without inventory:manage", () => {
    renderWithIntl(<AppRow app={app} canManage={false} />);
    expect(screen.queryByRole("button", { name: "Ignore" })).not.toBeInTheDocument();
  });
});

describe("readCallbackParams", () => {
  it("keeps only the expected parameters", () => {
    const params = readCallbackParams(new URLSearchParams("state=s&code=c&session_state=z&tenant=t&admin_consent=True"));
    expect(params).toEqual({ state: "s", code: "c", tenant: "t", admin_consent: "True" });
  });

  it("requires a state", () => {
    expect(readCallbackParams(new URLSearchParams("code=c"))).toBeNull();
  });
});
