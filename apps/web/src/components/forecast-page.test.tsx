import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";

import Forecasts from "@/app/(console)/forecasts/page";
import { api } from "@/lib/api";

vi.mock("@/components/shell", () => ({
  useSession: () => ({ data: { role: "administrator" } }),
  useDemoMode: () => ({ data: { demo_mode: false } }),
}));
vi.mock("@/lib/api", async (importOriginal) => ({
  ...await importOriginal<typeof import("@/lib/api")>(),
  api: vi.fn(),
}));
vi.mock("@/components/forecast-chart", () => ({
  ForecastChart: ({ rows }: { rows: unknown[] }) => <span>Chart points {rows.length}</span>,
}));

vi.mock("@/components/sales-replay", () => ({ SalesReplay: () => null }));

function load() {
  render(<QueryClientProvider client={new QueryClient()}><Forecasts /></QueryClientProvider>);
  fireEvent.change(screen.getByLabelText("Job id"), { target: { value: "test" } });
  fireEvent.click(screen.getByText("Load job"));
}

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

it("shows progress and cancels the active job", async () => {
  vi.mocked(api).mockResolvedValueOnce({
    status: "running", progress: { done: 12, total: 24, attempts: 1 }, can_cancel: true, rows: [],
  }).mockResolvedValue({ status: "cancelled", rows: [] });
  load();
  expect(await screen.findByRole("progressbar")).toHaveAttribute("value", "12");
  fireEvent.click(screen.getByText("Cancel job"));
  await waitFor(() => expect(api).toHaveBeenCalledWith("/api/v1/forecasts/test/cancel", { method: "POST" }));
  expect(await screen.findByText(/Status cancelled/)).toBeInTheDocument();
});

it("keeps stores separate and requests the next page on demand", async () => {
  const point = { item_id: "item", store_id: "one", prediction: 10, target_date: "2023-02-01", horizon: 7 };
  vi.mocked(api).mockResolvedValueOnce({
    status: "completed", has_more: true, rows: [point, { ...point, store_id: "two" }],
  }).mockResolvedValue({ status: "completed", has_more: false, rows: [{ ...point, item_id: "last" }] });
  load();
  expect(await screen.findByText("Chart points 1")).toBeInTheDocument();
  fireEvent.click(screen.getAllByRole("button", { name: "item" })[1]);
  expect(screen.getByText("item · two")).toBeInTheDocument();
  fireEvent.click(screen.getByText("Next"));
  expect(await screen.findByText("last · one")).toBeInTheDocument();
  expect(api).toHaveBeenLastCalledWith("/api/v1/forecasts/test?limit=48&offset=48", expect.anything());
  expect(screen.getByText("Next")).toBeDisabled();
});
