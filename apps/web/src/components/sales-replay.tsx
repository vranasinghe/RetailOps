"use client";

import { useState } from "react";
import { Area, CartesianGrid, ComposedChart, Line, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Field, controlClass } from "@/components/page";
import { Surface } from "@/components/ui/states";
import panel from "@/lib/replay.json";

function date(day: number) {
  return new Date(Date.UTC(2022, 0, 1 + day)).toISOString().slice(0, 10);
}

export function SalesReplay() {
  const [item, setItem] = useState<keyof typeof panel>("FOODS_1_003");
  const [store, setStore] = useState<keyof typeof panel[typeof item]>("CA_1");
  const [days, setDays] = useState(14);
  const [from, setFrom] = useState(date(364));
  const series = panel[item][store];
  const rows = Array.from({ length: 28 + days }, (_, i) => {
    const j = i - 28;
    const point = series.point[j];
    return {
      date: date(364 + i),
      history: series.history[i],
      forecast: point,
      actual: series.actual[j],
      interval: j < 0 ? undefined : [Math.max(0, point - series.radius[j]), point + series.radius[j]],
    };
  }).filter(row => row.date >= from);
  const totals = (values: number[]) => values.slice(0, days).reduce((a, b) => a + b, 0);

  return (
    <Surface className="mb-5 min-w-0">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold">Sales replay</h2>
          <p className="text-sm text-slate">Synthetic fixture · Seasonal naive v1 · History through {date(391)}</p>
        </div>
        <p className="text-sm tabular-nums" aria-live="polite">{days} days · <strong className="text-emerald-800">{totals(series.point)} forecast</strong> · {totals(series.actual)} actual units</p>
      </div>
      <div className="my-4 grid grid-cols-2 gap-3 lg:grid-cols-4">
        <Field label="Replay product"><select className={controlClass} value={item} onChange={e => setItem(e.target.value as typeof item)}>
          {Object.keys(panel).map(k => <option key={k}>{k}</option>)}</select></Field>
        <Field label="Replay store"><select className={controlClass} value={store} onChange={e => setStore(e.target.value as typeof store)}>
          {Object.keys(panel[item]).map(k => <option key={k}>{k}</option>)}</select></Field>
        <Field label="History from"><input type="date" className={controlClass + " min-w-0"} min={date(364)} max={date(391)} value={from}
          onChange={e => { if (e.target.validity.valid) setFrom(e.target.value); }} /></Field>
        <Field label="Replay horizon"><select className={controlClass} value={days} onChange={e => setDays(Number(e.target.value))}>
          {[7,14,28].map(n => <option key={n} value={n}>{n} days</option>)}</select></Field>
      </div>
      <div className="flex flex-wrap gap-x-5 gap-y-1 text-sm font-medium">
        <span className="text-blue-800">━ History</span><span className="text-emerald-800">┄ Forecast</span>
        <span className="text-amber-800">● Actual</span><span className="text-slate">Shading · nominal 80% interval</span>
      </div>
      <div className="mt-2 h-60 min-w-0">
        <ResponsiveContainer width="100%" height="100%">
          <ComposedChart data={rows} margin={{ right: 15, top: 10 }}>
            <CartesianGrid vertical={false} stroke="#e2e8f0" />
            <XAxis dataKey="date" tickFormatter={v => v.slice(5)} minTickGap={28} fontSize={12} />
            <YAxis width={32} allowDecimals={false} fontSize={12} />
            <Tooltip />
            <ReferenceLine x={date(391)} stroke="#64748b" strokeDasharray="3 3" />
            <Area dataKey="interval" fill="#99e2c9" fillOpacity={0.55} stroke="none" isAnimationActive={false} />
            <Line dataKey="history" stroke="#1d4ed8" dot={false} strokeWidth={2} isAnimationActive={false} />
            <Line dataKey="forecast" stroke="#047857" strokeDasharray="6 3" dot={false} strokeWidth={2.5} isAnimationActive={false} />
            <Line dataKey="actual" stroke="#b45309" dot={{ r: 2 }} isAnimationActive={false} />
          </ComposedChart>
        </ResponsiveContainer>
      </div>
      <p className="text-sm leading-6 text-slate">The dashed forecast repeats the last week. Bands use errors from ten earlier windows. Actuals are withheld synthetic sales. Live jobs below return point estimates only.</p>
      <details className="mt-3 text-sm"><summary className="cursor-pointer font-medium">Daily units and interval bounds</summary>
        <div className="max-h-64 overflow-auto"><table className="w-full text-right tabular-nums">
          <thead><tr>{["Date","History","Forecast","Range","Actual"].map(k => <th key={k} className="p-2">{k}</th>)}</tr></thead>
          <tbody>{rows.map(r => <tr key={r.date} className="border-t border-line"><th className="whitespace-nowrap p-2">{r.date}</th><td>{r.history ?? "—"}</td><td>{r.forecast ?? "—"}</td><td>{r.interval?.join("–") ?? "—"}</td><td>{r.actual ?? "—"}</td></tr>)}</tbody>
        </table></div>
      </details>
    </Surface>
  );
}
