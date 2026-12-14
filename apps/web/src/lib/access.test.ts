import { describe, expect, it } from "vitest";

import {
  administrationAllowed,
  canAdminister,
  canExport,
  canMutateOperations,
  canQueueForecast,
  writesAllowed,
} from "@/lib/access";
import { forecastSeries, inventoryLabel, replayLabel } from "@/lib/labels";
import type { ForecastPoint } from "@/lib/types";

describe("role gates", () => {
  it("keeps export away from viewers", () => {
    expect(canExport("viewer")).toBe(false);
    expect(canExport("business_analyst")).toBe(true);
  });

  it("keeps forecast jobs away from viewers", () => {
    expect(canQueueForecast("viewer")).toBe(false);
    expect(canQueueForecast("business_analyst")).toBe(true);
    expect(canQueueForecast("administrator")).toBe(true);
  });

  it("limits pipeline and inventory writes to operators", () => {
    expect(canMutateOperations("ml_engineer")).toBe(true);
    expect(canMutateOperations("administrator")).toBe(true);
    expect(canMutateOperations("business_analyst")).toBe(false);
  });

  it("limits release and user administration to administrators", () => {
    expect(canAdminister("administrator")).toBe(true);
    expect(canAdminister("ml_engineer")).toBe(false);
  });

  it("closes writes while the demonstration is on", () => {
    expect(writesAllowed("administrator", true)).toBe(false);
    expect(writesAllowed("administrator", false)).toBe(true);
    expect(administrationAllowed("administrator", true)).toBe(false);
  });
});

describe("labels", () => {
  it("leaves history empty when the forecast payload has predictions only", () => {
    const point = {
      item_id: "item",
      store_id: "store",
      origin_date: "2020-01-01",
      target_date: "2020-01-08",
      horizon: 7,
      prediction: 4,
      model_version: "3",
      dataset_version: "abc",
      feature_pipeline_version: "phase03.1",
    } satisfies ForecastPoint;
    expect(forecastSeries([point])).toEqual([
      { date: "2020-01-08", history: null, prediction: 4 },
    ]);
  });

  it("names synthetic, recorded, and missing inventory", () => {
    expect(inventoryLabel("synthetic")).toMatch(/Synthetic inventory/);
    expect(inventoryLabel("recorded")).toMatch(/Recorded inventory/);
    expect(inventoryLabel("missing")).toMatch(/not filled in/);
  });

  it("names synthetic monitoring and historical replay", () => {
    expect(replayLabel(true, "shift")).toMatch(/Synthetic monitoring/);
    expect(replayLabel(false, "historical_replay")).toMatch(/Historical replay/);
    expect(replayLabel(false, null)).toBeNull();
  });
});
