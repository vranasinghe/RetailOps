import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { ApiError } from "@/lib/api";
import { EmptyState, ErrorState } from "@/components/ui/states";

describe("states", () => {
  it("names the missing record", () => {
    render(<EmptyState title="No datasets" detail="The catalog returned no reports." />);
    expect(screen.getByRole("heading", { name: "No datasets" })).toBeInTheDocument();
  });

  it("quotes the API error code", () => {
    render(<ErrorState error={new ApiError(404, "no_report", "no drift report has been stored")} />);
    expect(screen.getByRole("alert")).toHaveTextContent("no_report: no drift report has been stored");
  });
});
