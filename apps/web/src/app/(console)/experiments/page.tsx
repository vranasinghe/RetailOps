"use client";

import { useQuery } from "@tanstack/react-query";
import { useState } from "react";

import { api } from "@/lib/api";
import type { ExperimentItem, ExperimentRun } from "@/lib/types";
import { PageTitle, controlClass } from "@/components/page";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

export default function ExperimentsPage() {
  const [name, setName] = useState("");
  const experiments = useQuery({
    queryKey: ["experiments"],
    queryFn: () => api<{ items: ExperimentItem[]; total: number }>("/api/v1/experiments"),
  });
  const runs = useQuery({
    queryKey: ["experiment-runs", name],
    queryFn: () => api<{ items: ExperimentRun[]; total: number }>(`/api/v1/experiments/${encodeURIComponent(name)}/runs`),
    enabled: name.length > 0,
  });

  return (
    <>
      <PageTitle
        title="Experiments"
        detail="The runs endpoint returns a run id and a status. MAE, RMSE, WAPE, RMSSE, and bias are not in this payload."
      />
      <Surface>
        {experiments.isLoading ? <LoadingBlock label="Loading experiments" /> : null}
        {experiments.isError ? <ErrorState error={experiments.error} /> : null}
        {experiments.data && experiments.data.total === 0 ? (
          <EmptyState title="No experiments" detail="Tracking returned an empty experiment list." />
        ) : null}
        {experiments.data && experiments.data.items.length > 0 ? (
          <label className="block text-sm font-medium">
            Experiment
            <select
              className={controlClass}
              value={name}
              onChange={(event) => setName(event.target.value)}
            >
              <option value="">Select an experiment</option>
              {experiments.data.items.map((item) => (
                <option key={item.experiment_id} value={item.name}>
                  {item.name}
                </option>
              ))}
            </select>
          </label>
        ) : null}
        <div className="mt-4">
          {!name ? <EmptyState title="No experiment selected" detail="Choose an experiment to load its runs." /> : null}
          {runs.isLoading ? <LoadingBlock label="Loading runs" /> : null}
          {runs.isError ? <ErrorState error={runs.error} /> : null}
          {runs.data && runs.data.total === 0 ? (
            <EmptyState title="No runs" detail="This experiment has no runs in the tracking response." />
          ) : null}
          {runs.data && runs.data.items.length > 0 ? (
            <ul className="space-y-2 text-sm">
              {runs.data.items.map((run) => (
                <li key={run.run_id}>
                  {run.run_id} · {run.status}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </Surface>
    </>
  );
}
