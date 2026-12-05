import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Boxes } from "lucide-react";
import { describe, expect, it, vi } from "vitest";

import { EmptyState, ErrorState } from "@/components/shared/states";
import { ApiError } from "@/lib/api/client";

import { renderWithIntl } from "./render";

vi.mock("@/lib/auth-client", () => ({ authClient: {} }));

describe("ErrorState", () => {
  it("translates known API error codes", () => {
    renderWithIntl(<ErrorState error={new ApiError(403, "forbidden", "x")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("You do not have permission to do this.");
  });

  it("falls back to a generic message for unknown errors, in Slovenian", () => {
    renderWithIntl(<ErrorState error={new Error("boom")} />, "sl");
    expect(screen.getByRole("alert")).toHaveTextContent("Prišlo je do napake. Poskusite znova.");
  });

  it("offers a retry action", async () => {
    const onRetry = vi.fn();
    renderWithIntl(<ErrorState error={null} onRetry={onRetry} />);
    await userEvent.click(screen.getByRole("button", { name: "Try again" }));
    expect(onRetry).toHaveBeenCalledOnce();
  });
});

describe("EmptyState", () => {
  it("renders title, description and action", () => {
    renderWithIntl(<EmptyState icon={Boxes} title="Nothing here" description="Add something" action={<button>Add</button>} />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
    expect(screen.getByText("Add something")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Add" })).toBeInTheDocument();
  });
});
