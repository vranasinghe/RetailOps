"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { replayLabel } from "@/lib/labels";
import type { ModelList, MonitoringSummary, Page, PerformanceReport, PipelineRun } from "@/lib/types";
import { PageTitle } from "@/components/page";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

function Card({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <Surface>
      <h2 className="text-sm font-semibold text-ink">{title}</h2>
      <div className="mt-3 text-sm leading-6 text-ink">{children}</div>
    </Surface>
  );
}

export default function OverviewPage() {
  const live = useQuery({ queryKey: ["health", "live"], queryFn: () => api<{ status: string }>("/health/live") });
  const ready = useQuery({
    queryKey: ["health", "ready"],
    queryFn: () => api<{ status: string; checks: Record<string, string> }>("/health/ready"),
  });
  const models = useQuery({ queryKey: ["models"], queryFn: () => api<ModelList>("/api/v1/models") });
  const performance = useQuery({
    queryKey: ["performance"],
    queryFn: () => api<PerformanceReport>("/api/v1/monitoring/performance"),
  });
  const summary = useQuery({
    queryKey: ["monitoring", "summary"],
    queryFn: () => api<MonitoringSummary>("/api/v1/monitoring/summary"),
  });
  const datasets = useQuery({
    queryKey: ["datasets", 0, 1],
    queryFn: () => api<Page<{ dataset_version: string }>>("/api/v1/datasets?limit=1&offset=0"),
  });
  const flows = useQuery({
    queryKey: ["pipeline-store"],
    queryFn: () => api<{ runs: PipelineRun[] }>("/pipelines/runs"),
  });

  return (
    <>
      <PageTitle
        title="Overview"
        detail="Operational figures come from the API. Missing reports are shown separately."
      />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3 border-l-4 border-emerald-700 bg-white p-4 text-sm">
        <div><strong>Synthetic walkthrough</strong><p className="text-slate">Inspect one forecast, then compare replenishment policies.</p></div>
        <div className="flex gap-4 font-medium text-emerald-800">
          <Link href="/forecasts" className="underline">Sales replay</Link>
          <Link href="/impact" className="underline">Policy comparison</Link>
        </div>
      </div>
      <div className="grid gap-4 md:grid-cols-2">
        <Card title="Process">
          {live.isLoading ? <LoadingBlock label="Loading liveness" /> : null}
          {live.isError ? <ErrorState error={live.error} /> : null}
          {live.data ? <p>Liveness: {live.data.status}</p> : null}
          {ready.isLoading ? <LoadingBlock label="Loading readiness" /> : null}
          {ready.isError ? <ErrorState error={ready.error} /> : null}
          {ready.data ? (
            <ul className="mt-2 space-y-1">
              <li>Readiness: {ready.data.status}</li>
              {Object.entries(ready.data.checks).map(([name, value]) => (
                <li key={name}>
                  {name}: {value}
                </li>
              ))}
            </ul>
          ) : null}
        </Card>
        <Card title="Champion">
          {models.isLoading ? <LoadingBlock label="Loading the registry" /> : null}
          {models.isError ? <ErrorState error={models.error} /> : null}
          {models.data ? (
            models.data.champion_version ? (
              <p>
                {models.data.model_name} alias points at version {models.data.champion_version}.
              </p>
            ) : (
              <EmptyState title="No champion alias" detail="The registry response did not include a champion version." />
            )
          ) : null}
        </Card>
        <Card title="Forecast error">
          {performance.isLoading ? <LoadingBlock label="Loading forecast scores" /> : null}
          {performance.isError ? <ErrorState error={performance.error} /> : null}
          {performance.data?.status === "scored" && performance.data.metrics ? (
            <ul>
              {Object.entries(performance.data.metrics).map(([name, value]) => (
                <li key={name}>
                  {name}: {value === null ? "not computed" : value}
                </li>
              ))}
            </ul>
          ) : null}
          {performance.data && performance.data.status !== "scored" ? (
            <p>{performance.data.detail ?? performance.data.status}</p>
          ) : null}
        </Card>
        <Card title="Monitoring">
          {summary.isLoading ? <LoadingBlock label="Loading monitoring" /> : null}
          {summary.isError ? <ErrorState error={summary.error} /> : null}
          {summary.data?.status === "no_report" ? (
            <EmptyState title="No monitoring report" detail={summary.data.detail ?? "No report has been stored."} />
          ) : null}
          {summary.data && summary.data.status !== "no_report" ? (
            <ul className="space-y-1">
              <li>Report: {summary.data.status}</li>
              <li>Performance field: {summary.data.performance}</li>
              <li>Concept drift claimed: {String(summary.data.concept_drift_claimed ?? false)}</li>
              {replayLabel(summary.data.synthetic, summary.data.scenario) ? (
                <li>{replayLabel(summary.data.synthetic, summary.data.scenario)}</li>
              ) : null}
            </ul>
          ) : null}
        </Card>
        <Card title="Datasets">
          {datasets.isLoading ? <LoadingBlock label="Loading datasets" /> : null}
          {datasets.isError ? <ErrorState error={datasets.error} /> : null}
          {datasets.data ? <p>{datasets.data.total} catalog reports.</p> : null}
        </Card>
        <Card title="Pipeline store">
          {flows.isLoading ? <LoadingBlock label="Loading pipeline runs" /> : null}
          {flows.isError ? <ErrorState error={flows.error} /> : null}
          {flows.data ? (
            flows.data.runs.length === 0 ? (
              <EmptyState title="No stored pipeline runs" detail="The pipeline store returned an empty list." />
            ) : (
              <p>{flows.data.runs.length} stored runs.</p>
            )
          ) : null}
        </Card>
      </div>
    </>
  );
}
