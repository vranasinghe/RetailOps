"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";

import { ApiError, api } from "@/lib/api";
import { writesAllowed } from "@/lib/access";
import { replayLabel } from "@/lib/labels";
import type { MonitoringSummary, PerformanceReport } from "@/lib/types";
import { PageTitle } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

type Drift = {
  scenario?: string | null;
  synthetic?: boolean | null;
  data_drift_detected?: boolean | null;
  prediction_drift_detected?: boolean | null;
  concept_drift_claimed?: boolean;
  method?: string;
  sample_size?: number;
};

type Alert = {
  id: string;
  status?: string;
  message?: string;
  name?: string;
};

function isNoReport(error: unknown): boolean {
  return error instanceof ApiError && error.code === "no_report";
}

export default function MonitoringPage() {
  const session = useSession();
  const client = useQueryClient();
  const role = session.data?.role ?? "viewer";
  const demo = useDemoMode();
  const operate = writesAllowed(role, demo.data?.demo_mode === true);
  const summary = useQuery({
    queryKey: ["monitoring", "summary"],
    queryFn: () => api<MonitoringSummary>("/api/v1/monitoring/summary"),
  });
  const drift = useQuery({
    queryKey: ["monitoring", "drift"],
    queryFn: () => api<Drift>("/api/v1/monitoring/drift"),
  });
  const performance = useQuery({
    queryKey: ["performance"],
    queryFn: () => api<PerformanceReport>("/api/v1/monitoring/performance"),
  });
  const alerts = useQuery({
    queryKey: ["alerts"],
    queryFn: () => api<{ items: Alert[]; total: number }>("/api/v1/monitoring/alerts"),
  });
  const acknowledge = useMutation({
    mutationFn: (id: string) =>
      api(`/api/v1/monitoring/alerts/${id}/acknowledge`, { method: "POST" }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["alerts"] });
    },
  });

  const banner = replayLabel(summary.data?.synthetic ?? drift.data?.synthetic, summary.data?.scenario ?? drift.data?.scenario);

  return (
    <>
      <PageTitle
        title="Monitoring"
        detail="Drift and scores are shown only when a stored report returns them. A distribution change is not labeled concept drift."
      />
      {banner ? <p className="mb-4 rounded-md bg-amber-50 px-3 py-2 text-sm">{banner}</p> : null}
      <div className="grid gap-4">
        <Surface>
          <h2 className="text-base font-semibold">Summary</h2>
          <div className="mt-3">
            {summary.isLoading ? <LoadingBlock label="Loading the monitoring summary" /> : null}
            {summary.isError ? <ErrorState error={summary.error} /> : null}
            {summary.data?.status === "no_report" ? (
              <EmptyState title="No monitoring report" detail={summary.data.detail ?? "No report has been stored."} />
            ) : null}
            {summary.data && summary.data.status !== "no_report" ? (
              <ul className="space-y-1 text-sm">
                <li>Status: {summary.data.status}</li>
                <li>Performance: {summary.data.performance}</li>
                <li>Data drift detected: {String(summary.data.data_drift_detected)}</li>
                <li>Prediction drift detected: {String(summary.data.prediction_drift_detected)}</li>
                <li>Concept drift claimed: {String(summary.data.concept_drift_claimed)}</li>
              </ul>
            ) : null}
          </div>
        </Surface>
        <Surface>
          <h2 className="text-base font-semibold">Drift report</h2>
          <div className="mt-3">
            {drift.isLoading ? <LoadingBlock label="Loading the drift report" /> : null}
            {drift.isError && isNoReport(drift.error) ? (
              <EmptyState title="No drift report" detail="No drift report has been stored." />
            ) : null}
            {drift.isError && !isNoReport(drift.error) ? <ErrorState error={drift.error} /> : null}
            {drift.data ? (
              <ul className="space-y-1 text-sm">
                <li>Method: {drift.data.method ?? "not recorded"}</li>
                <li>Sample size: {drift.data.sample_size ?? "not recorded"}</li>
                <li>Concept drift claimed: {String(drift.data.concept_drift_claimed ?? false)}</li>
              </ul>
            ) : null}
          </div>
        </Surface>
        <Surface>
          <h2 className="text-base font-semibold">Forecast performance</h2>
          <div className="mt-3 text-sm">
            {performance.isLoading ? <LoadingBlock label="Loading performance" /> : null}
            {performance.isError ? <ErrorState error={performance.error} /> : null}
            {performance.data && performance.data.status !== "scored" ? <p>{performance.data.detail}</p> : null}
            {performance.data?.status === "scored" && performance.data.metrics ? (
              <div className="space-y-3">
                <p>
                  Model version {performance.data.model_version}, targets{" "}
                  {performance.data.window?.first_target} to {performance.data.window?.last_target},
                  clock {performance.data.clock}. {performance.data.scored_rows} rows scored,{" "}
                  {performance.data.pending_rows} still waiting for actual sales.
                </p>
                <p>
                  {performance.data.performance_degraded
                    ? `Degraded: WAPE is above the ${performance.data.wape_threshold} threshold.`
                    : `Within the ${performance.data.wape_threshold} WAPE threshold.`}
                </p>
                <ul>
                  {Object.entries(performance.data.metrics).map(([name, value]) => (
                    <li key={name}>
                      {name}: {value === null ? "not computed" : value}
                    </li>
                  ))}
                </ul>
                <WapeBreakdown title="WAPE by category" values={performance.data.wape_by_category} />
                <WapeBreakdown title="WAPE by horizon (days)" values={performance.data.wape_by_horizon} />
                <WapeBreakdown title="WAPE by store" values={performance.data.wape_by_store} />
              </div>
            ) : null}
          </div>
        </Surface>
        <Surface>
          <h2 className="text-base font-semibold">Alerts</h2>
          <div className="mt-3">
            {alerts.isLoading ? <LoadingBlock label="Loading alerts" /> : null}
            {alerts.isError ? <ErrorState error={alerts.error} /> : null}
            {alerts.data && alerts.data.total === 0 ? (
              <EmptyState title="No alerts" detail="The monitoring store returned no alerts." />
            ) : null}
            {alerts.data && alerts.data.items.length > 0 ? (
              <ul className="space-y-3 text-sm">
                {alerts.data.items.map((alert) => (
                  <li key={alert.id} className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                    <span>
                      {alert.name ?? alert.message ?? alert.id} · {alert.status ?? "open"}
                    </span>
                    {operate ? (
                      <Button tone="quiet" onClick={() => acknowledge.mutate(alert.id)}>
                        Acknowledge
                      </Button>
                    ) : null}
                  </li>
                ))}
              </ul>
            ) : null}
            {acknowledge.isError ? (
              <div className="mt-3">
                <ErrorState error={acknowledge.error} />
              </div>
            ) : null}
          </div>
        </Surface>
      </div>
    </>
  );
}

function WapeBreakdown({ title, values }: { title: string; values?: Record<string, number | null> }) {
  if (!values || Object.keys(values).length === 0) return null;
  return (
    <div>
      <h3 className="font-medium">{title}</h3>
      <ul>
        {Object.entries(values).map(([name, value]) => (
          <li key={name}>
            {name}: {value === null ? "not computed" : value.toFixed(3)}
          </li>
        ))}
      </ul>
    </div>
  );
}
