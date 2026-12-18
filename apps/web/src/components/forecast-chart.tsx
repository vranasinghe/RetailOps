"use client";

import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

import { forecastSeries } from "@/lib/labels";
import type { ForecastPoint } from "@/lib/types";

export function ForecastChart({ rows }: { rows: ForecastPoint[] }) {
  const data = forecastSeries(rows);
  if (data.length === 0) return null;
  return (
    <figure className="h-80">
      <figcaption className="mb-3 text-sm leading-6 text-slate">
        Recorded history is the solid blue series. The prediction is the dashed emerald series. This job
        response has no history, so the blue series stays empty.
      </figcaption>
      <ResponsiveContainer width="100%" height="85%">
        <LineChart data={data} margin={{ top: 8, right: 8, left: 0, bottom: 0 }}>
          <CartesianGrid stroke="#E2E8F0" />
          <XAxis dataKey="date" tick={{ fill: "#64748B", fontSize: 12 }} />
          <YAxis tick={{ fill: "#64748B", fontSize: 12 }} />
          <Tooltip />
          <Legend />
          <Line
            type="monotone"
            dataKey="history"
            name="Recorded history"
            stroke="#2563EB"
            strokeWidth={2}
            connectNulls={false}
            isAnimationActive={false}
            dot={data.length < 4}
          />
          <Line
            type="monotone"
            dataKey="prediction"
            name="Prediction"
            stroke="#059669"
            strokeWidth={2}
            strokeDasharray="6 4"
            isAnimationActive={false}
            dot={data.length < 4}
          />
        </LineChart>
      </ResponsiveContainer>
    </figure>
  );
}
