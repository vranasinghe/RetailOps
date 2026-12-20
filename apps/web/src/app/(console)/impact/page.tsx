"use client";

import { useState } from "react";
import { PageTitle, controlClass } from "@/components/page";
import { Surface } from "@/components/ui/states";
import data from "@/lib/impact.json";

type Scenario = keyof typeof data;
type Policy = keyof typeof data.Normal.policies;
const proposed = "Cost optimized";
const money = (x: number) => (x / 100).toFixed(2);
const percent = (x: number) => (100 * x).toFixed(1) + "%";
const format = (x: number) => x.toFixed(2);
const metrics = [
  ["Operating cost", "cost", money],
  ["Stockout events", "events", format],
  ["Stockout days", "days", format],
  ["Lost units", "lost", format],
  ["Fill rate", "fill", percent],
  ["Cycle service", "service", percent],
  ["Holding cost", "holding", money],
  ["Turnover", "turnover", format],
  ["Expired units", "expired", format],
] as const;

export default function ImpactPage() {
  const [name, setName] = useState<Scenario>("Normal");
  const [baseline, setBaseline] = useState<Policy>("Deterministic");
  const group = data[name].policies;
  const a = group[baseline];
  const b = group[proposed];
  const changes = Object.entries(data).map(([scenario, row]) => {
    const cost = row.policies[baseline].cost;
    return { scenario, value: cost ? (cost - row.policies[proposed].cost) / cost : null };
  });
  const scale = Math.max(0.01, ...changes.map(({ value }) => Math.abs(value ?? 0)));
  return (
    <>
      <PageTitle title="Business Impact" detail="Synthetic development demonstration · Simulated inventory results across 24 independent 28-day paths per scenario. Costs use assumed currency units. No observed ROI." />
      <div className="mb-5 grid gap-4 sm:grid-cols-2">
        <label className="text-sm font-medium">Demand and supply scenario
          <select className={controlClass} value={name} onChange={e => setName(e.target.value as Scenario)}>
            {Object.keys(data).map(k => <option key={k}>{k}</option>)}
          </select>
        </label>
        <label className="text-sm font-medium">Compare cost optimization against
          <select className={controlClass} value={baseline} onChange={e => setBaseline(e.target.value as Policy)}>
            {Object.keys(group).filter(k => k !== proposed).map(k => <option key={k}>{k}</option>)}
          </select>
        </label>
      </div>
      <div className="grid gap-4 xl:grid-cols-2">
        <Surface>
          <h2 className="font-semibold">{name} · Mean per window</h2>
          <table className="mt-4 w-full text-right text-sm tabular-nums">
            <thead className="text-xs text-slate"><tr><th className="text-left">Measure</th><th>{baseline}</th><th>Cost optimized</th></tr></thead>
            <tbody>{metrics.map(([label, key, show]) => (
              <tr key={key} className="border-b border-line">
                <th scope="row" className="py-3 text-left font-normal">{label}</th>
                <td>{a[key] == null ? "—" : show(a[key])}</td>
                <td className="font-semibold">{b[key] == null ? "—" : show(b[key])}</td>
              </tr>
            ))}</tbody>
          </table>
          {baseline === "Deterministic" && <p className="mt-4 text-sm text-slate">Mean cost reduction {money(data[name].mean)} · 95% paired bootstrap interval {money(data[name].ci[0])} to {money(data[name].ci[1])}. The deterministic rule covers lead time only.</p>}
        </Surface>
        <Surface>
          <h2 className="font-semibold">Cost reduction by scenario</h2>
          <p className="my-3 text-sm text-slate">Positive values favor cost optimization. Select a row to inspect service levels.</p>
          {changes.map(({ scenario, value }) => (
            <button key={scenario} aria-pressed={scenario === name} onClick={() => setName(scenario as Scenario)}
              className="grid min-h-10 w-full grid-cols-[7.5rem_1fr_4rem] items-center gap-2 rounded px-1 text-left text-sm hover:bg-canvas aria-pressed:bg-canvas aria-pressed:font-semibold">
              {scenario}
              <span className="relative h-4 border-line">
                <span className="absolute left-1/2 h-full border-l border-slate-400"/>
                <span className="absolute top-1 h-2 rounded-sm" style={{width: Math.abs(value ?? 0) / scale * 50 + "%", left: (value ?? 0) < 0 ? "auto" : "50%", right: (value ?? 0) < 0 ? "50%" : "auto", background: (value ?? 0) < 0 ? "#b45309" : "#087568"}}/>
              </span>
              <span className="text-right tabular-nums">{value === null ? "—" : percent(value)}</span>
            </button>
          ))}
        </Surface>
      </div>
      <p className="mt-4 text-sm leading-6 text-slate">Each policy faces the same demand and delivery delays. Fill rate counts units served. Cycle service counts four-day reviews without lost sales. Turnover covers 28 days. Results use a fixed synthetic replay, independent of the active model.</p>
    </>
  );
}
