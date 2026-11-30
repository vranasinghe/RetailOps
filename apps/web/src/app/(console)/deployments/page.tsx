"use client";

import { useMutation } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { administrationAllowed, writesAllowed } from "@/lib/access";
import { Field, PageTitle, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { ConfirmDialog, DialogTrigger } from "@/components/ui/dialog";
import { EmptyState, ErrorState, Surface } from "@/components/ui/states";

export default function DeploymentsPage() {
  const session = useSession();
  const demo = useDemoMode();
  const role = session.data?.role ?? "viewer";
  const operate = writesAllowed(role, demo.data?.demo_mode === true);
  const release = administrationAllowed(role, demo.data?.demo_mode === true);
  const [receipt, setReceipt] = useState<string | null>(null);
  const [confirm, setConfirm] = useState(false);
  const [pendingBody, setPendingBody] = useState<{ model_name: string; version: string } | null>(null);
  const request = useMutation({
    mutationFn: (body: { model_name: string; version: string }) =>
      api<{ id: string; status: string }>("/api/v1/deployments", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (created) => {
      setConfirm(false);
      setReceipt(`Request ${created.id} is ${created.status}. Activation is a separate administrator action.`);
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
        detail="The API accepts a deployment request, an activation, and a rollback. It does not return a deployment list."
      />
      <Surface>
        <EmptyState
          title="No deployment list"
          detail="This screen shows the response from an action you take. It does not invent a release history."
        />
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
              ? "Activation and rollback are administrator actions on a known deployment id. They are not offered here as a one-click release because the API does not list deployments to choose from."
              : "Activation and rollback require an administrator."}
        </p>
      </Surface>
    </>
  );
}
