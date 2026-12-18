import { fireEvent, render, screen } from "@testing-library/react";
import { expect, test } from "vitest";

import ImpactPage from "@/app/(console)/impact/page";

test("business impact exposes losses and keeps the simulation label visible", () => {
  render(<ImpactPage />);
  expect(screen.getByText(/Synthetic development demonstration/)).toBeVisible();
  expect(screen.getByText(/95% paired bootstrap/)).toBeVisible();
  fireEvent.change(screen.getByLabelText(/Compare cost optimization/), { target: { value: "Probabilistic" } });
  const surge = screen.getByRole("button", { name: /Demand surge/ });
  expect(surge).toHaveTextContent("-2.0%");
  fireEvent.click(surge);
  expect(screen.getByRole("heading", { name: /Demand surge/ })).toBeVisible();
  expect(screen.queryByText(/95% paired bootstrap/)).toBeNull();
  expect(screen.getByText(/No observed ROI/)).toBeVisible();
});
