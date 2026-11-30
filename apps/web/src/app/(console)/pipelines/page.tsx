"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { writesAllowed } from "@/lib/access";
import type { Page, PipelineRun } from "@/lib/types";
import { Field, PageTitle, Pager, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, DialogTrigger } from "@/components/ui/dialog";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

const LIMIT = 10;

export default function PipelinesPage() {
  const session = useSession();
  const client = useQueryClient();
  const [offset, setOffset] = useState(0);
  const [flow, setFlow] = useState("");
  const [open, setOpen] = useState(false);
  const role = session.data?.role ?? "viewer";
  const demo = useDemoMode();
  const operate = writesAllowed(role, demo.data?.demo_mode === true);
  const recorded = useQuery({
    queryKey: ["pipeline-requests", offset],
    queryFn: () => api<Page<PipelineRun>>(`/api/v1/pipelines/runs?limit=${LIMIT}&offset=${offset}`),
  });
  const stored = useQuery({
    queryKey: ["pipeline-store"],
    queryFn: () => api<{ runs: PipelineRun[] }>("/pipelines/runs"),
  });
  const start = useMutation({
    mutationFn: () =>
      api<{ id: string; status: string }>("/api/v1/pipelines/runs", {
        method: "POST",
        body: JSON.stringify({
          flow_name: flow,
          idempotency_key: crypto.randomUUID(),
          parameters: {},
        }),
      }),
    onSuccess: async () => {
      setOpen(false);
      await client.invalidateQueries({ queryKey: ["pipeline-requests"] });
    },
  });

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setOpen(true);
  }

  return (
    <>
      <PageTitle
        title="ML Pipelines"
        detail="A 202 response records the request. It does not mean a Prefect flow started. Stored runs come from the pipeline database."
      />
      <Surface>
        <h2 className="text-base font-semibold">Recorded requests</h2>
        {operate ? (
          <form className="mt-4 flex flex-col gap-3 sm:flex-row" onSubmit={onSubmit}>
            <Field label="Flow name">
              <input className={controlClass} value={flow} onChange={(event) => setFlow(event.target.value)} required />
            </Field>
            <div className="sm:self-end">
              <Button type="submit">Record request</Button>
            </div>
          </form>
        ) : (
          <p className="mt-3 text-sm text-slate">Recording a pipeline request requires an administrator or ML engineer.</p>
        )}
        <ConfirmDialog
          title="Record this pipeline request"
          description="The API stores the request with status recorded when Prefect is not started from this call."
          confirmLabel="Record"
          open={open}
          onOpenChange={setOpen}
          pending={start.isPending}
          onConfirm={() => start.mutate()}
        >
          <DialogTrigger>
            <span className="sr-only">Confirm pipeline request</span>
          </DialogTrigger>
        </ConfirmDialog>
        {start.isError ? (
          <div className="mt-4">
            <ErrorState error={start.error} />
          </div>
        ) : null}
        <div className="mt-4">
          {recorded.isLoading ? <LoadingBlock label="Loading pipeline requests" /> : null}
          {recorded.isError ? <ErrorState error={recorded.error} /> : null}
          {recorded.data && recorded.data.total === 0 ? (
            <EmptyState title="No recorded requests" detail="The API has no pipeline requests in this database." />
          ) : null}
          {recorded.data && recorded.data.items.length > 0 ? (
            <ul className="space-y-2 text-sm">
              {recorded.data.items.map((item, index) => (
                <li key={item.id ?? `${item.flow_name}-${index}`}>
                  {item.flow_name ?? "unnamed"} · {item.status ?? "unknown"} · prefect flow{" "}
                  {item.prefect_flow_run_id ?? "not assigned"}
                </li>
              ))}
            </ul>
          ) : null}
          {recorded.data ? (
            <Pager
              offset={recorded.data.offset}
              limit={recorded.data.limit}
              total={recorded.data.total}
              onPage={setOffset}
            />
          ) : null}
        </div>
      </Surface>
      <Surface className="mt-4">
        <h2 className="text-base font-semibold">Pipeline store</h2>
        <div className="mt-4">
          {stored.isLoading ? <LoadingBlock label="Loading stored runs" /> : null}
          {stored.isError ? <ErrorState error={stored.error} /> : null}
          {stored.data && stored.data.runs.length === 0 ? (
            <EmptyState title="No stored runs" detail="The pipeline store returned an empty list." />
          ) : null}
          {stored.data && stored.data.runs.length > 0 ? (
            <ul className="space-y-2 text-sm">
              {stored.data.runs.map((run) => (
                <li key={run.id}>
                  {run.flow_name} · {run.status}
                  {run.failure_reason ? ` · ${run.failure_reason}` : ""}
                </li>
              ))}
            </ul>
          ) : null}
        </div>
      </Surface>
    </>
  );
}
