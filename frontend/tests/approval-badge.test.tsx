import { screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ApprovalBadge } from "@/features/inventory/approval-badge";
import { APPROVAL_STATUSES } from "@/lib/api/types";

import { renderWithIntl } from "./render";

describe("ApprovalBadge", () => {
  it.each([
    ["needs_review", "Needs review"],
    ["approved_with_restrictions", "Approved with restrictions"],
    ["blocked", "Blocked"],
  ] as const)("labels %s in words, not only colour", (status, label) => {
    renderWithIntl(<ApprovalBadge status={status} />);
    expect(screen.getByText(label)).toBeInTheDocument();
  });

  it("has a label for every status", () => {
    for (const status of APPROVAL_STATUSES) {
      const { unmount } = renderWithIntl(<ApprovalBadge status={status} />);
      expect(document.body.textContent).not.toContain("inventory.approval");
      unmount();
    }
  });
});
