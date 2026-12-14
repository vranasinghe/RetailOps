"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { canExport, canQueueForecast } from "@/lib/access";
import type { ForecastJob } from "@/lib/types";
import { ForecastChart } from "@/components/forecast-chart";
import { Field, PageTitle, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

export default function ForecastsPage() {
  const session = useSession();
  const [jobId, setJobId] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [formError, setFormError] = useState<unknown>(null);
  const job = useQuery({
    queryKey: ["forecast", activeId],
    queryFn: () => api<ForecastJob>(`/api/v1/forecasts/${activeId}`),
    enabled: Boolean(activeId),
  });
  const create = useMutation({
    mutationFn: (body: { dataset_version: string; origin: string; horizons: number[] }) =>
      api<{ id: string; status: string }>("/api/v1/forecasts", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (created) => {
      setFormError(null);
      setActiveId(created.id);
      setJobId(created.id);
    },
    onError: (error) => setFormError(error),
  });

  function onCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const horizons = String(form.get("horizons") ?? "7")
      .split(",")
      .map((part) => Number(part.trim()))
      .filter((value) => Number.isFinite(value));
    create.mutate({
      dataset_version: String(form.get("dataset_version") ?? ""),
      origin: String(form.get("origin") ?? ""),
      horizons,
    });
  }

  async function download() {
    if (!activeId) return;
    const response = await fetch(`/api/v1/forecasts/${activeId}/export`, { credentials: "include" });
    if (!response.ok) {
      setFormError(new Error("Export was refused."));
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${activeId}.csv`;
    anchor.click();
    URL.revokeObjectURL(url);
  }

  const role = session.data?.role ?? "viewer";
  const demo = useDemoMode();

  return (
    <>
      <PageTitle
        title="Demand Forecasts"
        detail="Jobs and rows come from the forecast API. History is plotted only when the response includes it."
      />
      <Surface>
        {demo.data?.demo_mode ? (
          <p className="text-sm leading-6 text-slate">
            Queueing a forecast is closed in the read-only demonstration. Load an existing job id to view its rows.
          </p>
        ) : !canQueueForecast(role) ? (
          <p className="text-sm leading-6 text-slate">
            Queueing a forecast requires an analyst, ML engineer, or administrator. Load an existing job id to view its rows.
          </p>
        ) : (
          <form className="grid gap-4 md:grid-cols-3" onSubmit={onCreate}>
            <Field label="Dataset version">
              <input className={controlClass} name="dataset_version" required />
            </Field>
            <Field label="Origin date">
              <input className={controlClass} name="origin" type="date" required />
            </Field>
            <Field label="Horizons">
              <input className={controlClass} name="horizons" defaultValue="7" />
            </Field>
            <div className="md:col-span-3">
              <Button type="submit" disabled={create.isPending}>
                Queue forecast
              </Button>
            </div>
          </form>
        )}
        {formError ? (
          <div className="mt-4">
            <ErrorState error={formError} />
          </div>
        ) : null}
      </Surface>
      <Surface className="mt-4">
        <form
          className="flex flex-col gap-3 sm:flex-row"
          onSubmit={(event) => {
            event.preventDefault();
            setActiveId(jobId.trim() || null);
          }}
        >
          <Field label="Job id">
            <input className={controlClass} value={jobId} onChange={(event) => setJobId(event.target.value)} />
          </Field>
          <div className="sm:self-end">
            <Button type="submit">Load job</Button>
          </div>
        </form>
        <div className="mt-4">
          {!activeId ? <EmptyState title="No job selected" detail="Queue a forecast or load a job id." /> : null}
          {job.isLoading ? <LoadingBlock label="Loading the forecast job" /> : null}
          {job.isError ? <ErrorState error={job.error} /> : null}
          {job.data ? (
            <div className="space-y-4">
              <p>
                Status {job.data.status}. Model {job.data.model_name || "not recorded"}{" "}
                {job.data.model_version || ""}. Dataset {job.data.dataset_version}.
              </p>
              {job.data.error ? <ErrorState error={new Error(job.data.error)} /> : null}
              {job.data.rows.length === 0 ? (
                <EmptyState title="No prediction rows" detail="The job has not written forecast rows." />
              ) : (
                <ForecastChart rows={job.data.rows} />
              )}
              <Button tone="quiet" disabled={!canExport(role)} onClick={() => void download()}>
                {canExport(role) ? "Export CSV" : "Export is not available for this role"}
              </Button>
            </div>
          ) : null}
        </div>
      </Surface>
    </>
  );
}
