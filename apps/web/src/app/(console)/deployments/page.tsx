"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { administrationAllowed, writesAllowed } from "@/lib/access";
import type { Deployment, Page } from "@/lib/types";
import { Field, PageTitle, Pager, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, DialogTrigger } from "@/components/ui/dialog";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

const LIMIT = 10;

export default function DeploymentsPage() {
  const session = useSession();
  const demo = useDemoMode();
  const role = session.data?.role ?? "viewer";
  const operate = writesAllowed(role, demo.data?.demo_mode === true);
  const release = administrationAllowed(role, demo.data?.demo_mode === true);
  const [receipt, setReceipt] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [pendingBody, setPendingBody] = useState<{ model_name: string; version: string } | null>(null);
  const [offset, setOffset] = useState(0);
  const [rollbackTarget, setRollbackTarget] = useState<{ id: string; version: string } | null>(null);
  const client = useQueryClient();
  const history = useQuery({
    queryKey: ["deployments", offset],
    queryFn: () => api<Page<Deployment>>(`/api/v1/deployments?limit=${LIMIT}&offset=${offset}`),
  });
  const rollback = useMutation({
    mutationFn: (target: { id: string; version: string }) =>
      api<{ id: string; status: string; version: string }>(`/api/v1/deployments/${target.id}/rollback`, {
        method: "POST",
        body: JSON.stringify({ version: target.version }),
      }),
    onSuccess: async (result) => {
      setRollbackTarget(null);
      setReceipt(`Rollback ${result.id} is ${result.status}. Version ${result.version} is the champion.`);
      await client.invalidateQueries({ queryKey: ["deployments"] });
    },
  });
  const request = useMutation({
    mutationFn: (body: { model_name: string; version: string }) =>
      api<{ id: string; status: string }>("/api/v1/deployments", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: async (created) => {
      setConfirm(false);
      setReceipt(`Request ${created.id} is ${created.status}. Activation is a separate administrator action.`);
      await client.invalidateQueries({ queryKey: ["deployments"] });
    },
  });

  function onRequest(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPendingBody({
      model_name: String(form.get("model_name") ?? ""),
      version: String(form.get("version") ?? ""),
    });
    setConfirm(true);
  }

  return (
    <>
      <PageTitle
        title="Deployments"
        detail="Every request, activation, and rollback is a row in the history. A rollback is its own row and names the deployment it reverses."
      />
      <Surface className="mb-4">
        <h2 className="text-base font-semibold">History</h2>
        <div className="mt-4">
          {history.isLoading ? <LoadingBlock label="Loading deployments" /> : null}
          {history.isError ? <ErrorState error={history.error} /> : null}
          {history.data && history.data.total === 0 ? (
            <EmptyState title="No deployments yet" detail="The API has no deployment rows in this database." />
          ) : null}
          {history.data && history.data.items.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[48rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-slate">
                    <th className="py-2 pr-3 font-medium">Created</th>
                    <th className="py-2 pr-3 font-medium">Model</th>
                    <th className="py-2 pr-3 font-medium">Version</th>
                    <th className="py-2 pr-3 font-medium">Previous</th>
                    <th className="py-2 pr-3 font-medium">Status</th>
                    <th className="py-2 pr-3 font-medium">By</th>
                    <th className="py-2 font-medium">Detail</th>
                  </tr>
                </thead>
                <tbody>
                  {history.data.items.map((row) => (
                    <tr key={row.id} className="border-b border-line align-top">
                      <td className="py-2 pr-3">{row.created_at}</td>
                      <td className="py-2 pr-3">{row.model_name}</td>
                      <td className="py-2 pr-3">{row.version}</td>
                      <td className="py-2 pr-3">{row.previous_champion ?? "none"}</td>
                      <td className="py-2 pr-3">{row.status}</td>
                      <td className="py-2 pr-3">{row.decided_by ?? row.requested_by}</td>
                      <td className="py-2">
                        {row.rollback_of ? `Rollback of ${row.rollback_of}. ` : ""}
                        {row.health_detail ?? ""}
                        {release && row.previous_champion && (row.status === "active" || row.status === "superseded") ? (
                          <Button
                            className="ml-2"
                            onClick={() => setRollbackTarget({ id: row.id, version: row.previous_champion ?? "" })}
                          >
                            Roll back to {row.previous_champion}
                          </Button>
                        ) : null}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {history.data ? (
            <Pager offset={history.data.offset} limit={history.data.limit} total={history.data.total} onPage={setOffset} />
          ) : null}
        </div>
        <ConfirmDialog
          title="Roll back the champion"
          description={`Version ${rollbackTarget?.version ?? ""} becomes the champion after its health check passes. A failed check leaves the champion as it is.`}
          confirmLabel="Roll back"
          open={rollbackTarget !== null}
          onOpenChange={(open) => {
            if (!open) setRollbackTarget(null);
          }}
          pending={rollback.isPending}
          onConfirm={() => {
            if (rollbackTarget) rollback.mutate(rollbackTarget);
          }}
        >
          <DialogTrigger>
            <span className="sr-only">Confirm rollback</span>
          </DialogTrigger>
        </ConfirmDialog>
        {rollback.isError ? (
          <div className="mt-4">
            <ErrorState error={rollback.error} />
          </div>
        ) : null}
      </Surface>
      <Surface>
        {operate ? (
          <form className="mt-4 grid gap-4 md:grid-cols-2" onSubmit={onRequest}>
            <Field label="Model name">
              <input className={controlClass} name="model_name" defaultValue="retailops-demand" required />
            </Field>
            <Field label="Version">
              <input className={controlClass} name="version" required />
            </Field>
            <div className="md:col-span-2">
              <Button type="submit">Request deployment</Button>
            </div>
          </form>
        ) : (
          <p className="mt-4 text-sm text-slate">Requesting a deployment requires an administrator or ML engineer.</p>
        )}
        <ConfirmDialog
          title="Request this deployment"
          description="This records a requested deployment. It does not move the champion alias."
          confirmLabel="Request"
          open={confirm}
          onOpenChange={setConfirm}
          pending={request.isPending}
          onConfirm={() => {
            if (pendingBody) request.mutate(pendingBody);
          }}
        >
          <DialogTrigger>
            <span className="sr-only">Confirm deployment request</span>
          </DialogTrigger>
        </ConfirmDialog>
        {request.isError ? (
          <div className="mt-4">
            <ErrorState error={request.error} />
          </div>
        ) : null}
        {receipt ? <p className="mt-4 text-sm">{receipt}</p> : null}
        <p className="mt-4 text-sm leading-6 text-slate">
          {demo.data?.demo_mode
            ? "Activation and rollback are closed in the read-only demonstration."
            : release
              ? "Activation is an administrator API action on a requested deployment. Rollback is offered on rows that recorded a previous champion."
              : "Activation and rollback require an administrator."}
        </p>
      </Surface>
    </>
  );
}
