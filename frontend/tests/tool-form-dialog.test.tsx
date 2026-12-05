import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ApiError } from "@/lib/api/client";
import type { AiTool } from "@/lib/api/types";

import { renderWithIntl } from "./render";

const mutate = vi.fn();
const update = vi.fn();

vi.mock("@/lib/auth-client", () => ({ authClient: {} }));
vi.mock("@/i18n/navigation", () => ({
  Link: ({ href, children }: { href: string; children: ReactNode }) => <a href={href}>{children}</a>,
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/features/organizations/active-organization", () => ({
  useActiveOrganization: () => ({ organizationId: "o1", can: () => true }),
}));
vi.mock("@/features/departments/api", () => ({ useDepartments: () => ({ data: { items: [] } }) }));
vi.mock("@/features/members/api", () => ({ useMembers: () => ({ data: { items: [] } }) }));
vi.mock("@/features/inventory/api", () => ({
  useCreateAiTool: () => ({ mutate, isPending: false }),
  useUpdateAiTool: () => ({ mutate: update, isPending: false }),
  useCatalogSearch: () => ({ data: [] }),
}));

import { ToolFormDialog } from "@/features/inventory/tool-form-dialog";

function rejectWith(code: string) {
  mutate.mockImplementation((_body, options: { onError: (e: unknown) => void }) =>
    options.onError(
      new ApiError(409, code, "x", { matches: [{ id: "t1", name: "Midjourney", reason: "similar_name", archived: false }] }),
    ),
  );
}

async function openAndSubmit(name: string) {
  const user = userEvent.setup();
  renderWithIntl(<ToolFormDialog trigger={<button>Add AI tool</button>} />);
  await user.click(screen.getByRole("button", { name: "Add AI tool" }));
  await user.type(screen.getByLabelText("Name"), name);
  await user.click(screen.getByRole("button", { name: "Add tool" }));
  return user;
}

describe("ToolFormDialog", () => {
  // A function returned from beforeEach is run as teardown, so do not return the mock.
  beforeEach(() => {
    mutate.mockReset();
    update.mockReset();
  });

  it("requires a name before submitting", async () => {
    const user = userEvent.setup();
    renderWithIntl(<ToolFormDialog trigger={<button>Add AI tool</button>} />);
    await user.click(screen.getByRole("button", { name: "Add AI tool" }));
    await user.click(screen.getByRole("button", { name: "Add tool" }));
    expect(await screen.findByText("This field is required.")).toBeInTheDocument();
    expect(mutate).not.toHaveBeenCalled();
  });

  it("sends empty optional fields as null and defaults to needs review", async () => {
    await openAndSubmit("Contract Summarizer");
    await waitFor(() => expect(mutate).toHaveBeenCalledOnce());
    expect(mutate.mock.calls[0][0]).toMatchObject({
      name: "Contract Summarizer",
      vendor: null,
      website: null,
      approval_status: "needs_review",
      department_id: null,
      owner_user_id: null,
      catalog_key: null,
      allow_similar: false,
    });
  });

  it("asks for confirmation on similar names and resubmits with allow_similar", async () => {
    rejectWith("possible_duplicate");
    const user = await openAndSubmit("Midjourny");
    expect(await screen.findByText("Similar tools found")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Midjourney" })).toHaveAttribute("href", "/inventory/t1");

    mutate.mockReset();
    await user.click(screen.getByRole("button", { name: "Add anyway" }));
    await waitFor(() => expect(mutate).toHaveBeenCalledOnce());
    expect(mutate.mock.calls[0][0]).toMatchObject({ name: "Midjourny", allow_similar: true });
  });

  it("offers no override for exact duplicates", async () => {
    rejectWith("duplicate_tool");
    await openAndSubmit("Midjourney");
    expect(await screen.findByText("Already in the inventory")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Add anyway" })).not.toBeInTheDocument();
  });

  it("sends only the changed fields when editing", async () => {
    const tool = {
      id: "t1", name: "ChatGPT", vendor: "OpenAI", website: "https://chatgpt.com", category: "general_assistant",
      tool_type: "standalone", approval_status: "needs_review", department: null, owner: null,
      description: null, business_purpose: null, notes: null, aliases: [],
    } as unknown as AiTool;
    const user = userEvent.setup();
    renderWithIntl(<ToolFormDialog tool={tool} trigger={<button>Edit</button>} />);
    await user.click(screen.getByRole("button", { name: "Edit" }));
    await user.type(screen.getByLabelText("Business purpose (Optional)"), "Drafting");
    await user.click(screen.getByRole("button", { name: "Save changes" }));
    await waitFor(() => expect(update).toHaveBeenCalledOnce());
    expect(update.mock.calls[0][0]).toEqual({ business_purpose: "Drafting" });
  });
});
