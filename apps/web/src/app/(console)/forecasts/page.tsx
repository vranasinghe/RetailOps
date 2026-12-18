"use client";
import { SalesReplay } from "@/components/sales-replay";

import { useMutation, useQuery } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { canExport, canQueueForecast } from "@/lib/access";
import type { ForecastJob } from "@/lib/types";
import dynamic from "next/dynamic";
import { Field, PageTitle, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

const ForecastChart = dynamic(() => import("@/components/forecast-chart").then((m) => m.ForecastChart), {
  ssr: false,
  loading: () => <LoadingBlock label="Loading forecast chart" />,
});

function ForecastPageRows({ rows }: Pick<ForecastJob, "rows">) {
  const [selected, setSelected] = useState(0);
  const point = rows[selected] ?? rows[0];
  const series = rows.filter((r) => r.item_id === point.item_id && r.store_id === point.store_id)
    .sort((a, b) => a.horizon - b.horizon);
  return (
    <section className="min-w-0">
      <h3 className="break-words font-semibold">{point.item_id} · {point.store_id}</h3>
      <ForecastChart rows={series} />
      <div className="max-h-80 overflow-auto">
        <table className="w-full text-left text-sm tabular-nums">
          <thead className="sticky top-0 bg-white"><tr><th>Item</th><th>Store</th><th>Target</th><th>Units</th></tr></thead>
          <tbody>{rows.map((row, i) => (
            <tr className="border-t border-line" key={i}>
              <td><button type="button" className="py-2 pr-3 underline" onClick={() => setSelected(i)}
                aria-pressed={row.item_id === point.item_id && row.store_id === point.store_id}>{row.item_id}</button></td>
              <td>{row.store_id}</td><td className="whitespace-nowrap pr-3">{row.target_date}</td>
              <td>{row.prediction.toFixed(2)}</td>
            </tr>
          ))}</tbody>
        </table>
      </div>
    </section>
  );
}

export default function ForecastsPage() {
  const session = useSession();
  const [jobId, setJobId] = useState("");
  const [activeId, setActiveId] = useState<string | null>(null);
  const [formError, setFormError] = useState<unknown>(null);
  const [offset, setOffset] = useState(0);
  const job = useQuery({
    queryKey: ["forecast", activeId, offset],
    queryFn: ({ signal }) => api<ForecastJob>(`/api/v1/forecasts/${encodeURIComponent(activeId!)}?limit=48&offset=${offset}`, { signal }),
    refetchInterval: ({ state }) => ["queued", "running"].includes(state.data?.status ?? "") ? 2000 : false,
    staleTime: 15000,
    enabled: Boolean(activeId),
  });
  const cancel = useMutation({
    mutationFn: () => api(`/api/v1/forecasts/${encodeURIComponent(activeId!)}/cancel`, { method: "POST" }),
    onSuccess: () => job.refetch(),
    onError: (error) => setFormError(error),
  });
  const create = useMutation({
    mutationFn: (body: { dataset_version: string; origin: string; horizons: number[]; products: string[]; categories: string[]; stores: string[] }) =>
      api<{ id: string; status: string }>("/api/v1/forecasts", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (created) => {
      setFormError(null);
      setOffset(0);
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
    const ids = (name: string) => String(form.get(name) ?? "").split(",").map((v) => v.trim()).filter(Boolean);
    create.mutate({
      stores: ids("stores"),
      products: ids("products"),
      categories: ids("categories"),
      dataset_version: String(form.get("dataset_version") ?? ""),
      origin: String(form.get("origin") ?? ""),
      horizons,
    });
  }

  async function download() {
    if (!activeId) return;
    const anchor = document.createElement("a");
    anchor.href = `/api/v1/forecasts/${encodeURIComponent(activeId)}/export`;
    anchor.download = `${activeId}.csv`;
    anchor.click();

  }

  const role = session.data?.role ?? "viewer";
  const demo = useDemoMode();

  return (
    <>
      <PageTitle
        title="Demand Forecasts"
        detail="Explore a synthetic holdout or inspect a forecast job from the API."
      />
      <SalesReplay />
      <h2 className="mb-3 text-lg font-semibold">Live forecast jobs</h2>
      <p className="mb-3 text-sm text-slate">Use comma-separated IDs. Blank filters include all available series.</p>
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
            <Field label="Stores"><input className={controlClass} name="stores" placeholder="All stores" /></Field>
            <Field label="Categories"><input className={controlClass} name="categories" placeholder="All categories" /></Field>
            <Field label="Products"><input className={controlClass} name="products" placeholder="All products" /></Field>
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
            setOffset(0);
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
                Status {job.data.status}. Origin {job.data.origin}. Refreshed {new Date(job.dataUpdatedAt).toLocaleString()}. Model {job.data.model_name || "not recorded"}{" "}
                {job.data.model_version || ""}. Dataset {job.data.dataset_version}.
              </p>
              {job.data.error ? <ErrorState error={new Error(job.data.error)} /> : null}
              {["queued", "running"].includes(job.data.status) ? (
                <div role="status" className="space-y-2">
                  <progress className="w-full accent-emerald-700" aria-label="Forecast progress"
                    max={job.data.progress?.total || 1} value={job.data.progress?.total ? job.data.progress.done : undefined} />
                  <p>{job.data.progress?.done ?? 0} of {job.data.progress?.total || "unknown"} series · Attempt {job.data.progress?.attempts ?? 0}</p>
                  {job.data.can_cancel && !demo.data?.demo_mode &&
                    <Button tone="quiet" disabled={cancel.isPending} onClick={() => cancel.mutate()}>Cancel job</Button>}
                </div>
              ) : job.data.rows.length === 0 ? (
                <EmptyState title="No prediction rows" detail="The job has not written forecast rows." />
              ) : (
                <>
                  <ForecastPageRows key={activeId + String(offset)} rows={job.data.rows} />
                  <div className="flex flex-wrap items-center gap-3">
                    <Button tone="quiet" disabled={!offset} onClick={() => setOffset(offset - 48)}>Previous</Button>
                    <span>Rows {offset + 1}–{offset + job.data.rows.length}</span>
                    <Button tone="quiet" disabled={!job.data.has_more} onClick={() => setOffset(offset + 48)}>Next</Button>
                  </div>
                </>
              )}
              <Button tone="quiet" disabled={!canExport(role) || job.data.status !== "completed"} onClick={() => void download()}>
                {canExport(role) ? "Export CSV" : "Export is not available for this role"}
              </Button>
            </div>
          ) : null}
        </div>
      </Surface>
    </>
  );
}
