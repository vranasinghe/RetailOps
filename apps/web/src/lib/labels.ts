import type { ForecastPoint } from "@/lib/types";

export type ChartRow = {
  date: string;
  history: number | null;
  prediction: number;
};

export function forecastSeries(rows: ForecastPoint[]): ChartRow[] {
  return rows.map((row) => ({
    date: row.target_date,
    history: null,
    prediction: row.prediction,
  }));
}

export function inventoryLabel(source: string): string {
  if (source === "synthetic") {
    return "Synthetic inventory. This is not a store count.";
  }
  if (source === "recorded") {
    return "Recorded inventory.";
  }
  if (source === "missing") {
    return "No inventory row. The quantity is not filled in.";
  }
  return `Source reported by the API: ${source}`;
}

export function replayLabel(synthetic: boolean | null | undefined, scenario: string | null | undefined): string | null {
  if (synthetic) {
    return "Synthetic monitoring data. This is not a live store feed.";
  }
  if (scenario && /replay/i.test(scenario)) {
    return "Historical replay. This is not the current operating day.";
  }
  return null;
}
