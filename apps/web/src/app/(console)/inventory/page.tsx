"use client";

import { useMutation } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { writesAllowed } from "@/lib/access";
import { inventoryLabel } from "@/lib/labels";
import type { InventoryDecision } from "@/lib/types";
import { Field, PageTitle, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Replenishment } from "@/components/replenishment";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

export default function InventoryPage() {
  const session = useSession();
  const [decision, setDecision] = useState<InventoryDecision | null>(null);
  const [lookupError, setLookupError] = useState<unknown>(null);
  const [writeMessage, setWriteMessage] = useState<string | null>(null);
  const lookup = useMutation({
    mutationFn: (path: string) => api<InventoryDecision>(path),
    onSuccess: (value) => {
      setLookupError(null);
      setDecision(value);
    },
    onError: (error) => {
      setDecision(null);
      setLookupError(error);
    },
  });
  const create = useMutation({
    mutationFn: (body: Record<string, string | number | null>) =>
      api<{ id: string; source: string }>("/api/v1/inventory", {
        method: "POST",
        body: JSON.stringify(body),
      }),
    onSuccess: (created) => setWriteMessage(`${inventoryLabel(created.source)} Record ${created.id}.`),
  });
  const role = session.data?.role ?? "viewer";
  const demo = useDemoMode();
  const operate = writesAllowed(role, demo.data?.demo_mode === true);

  function onLookup(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const item = encodeURIComponent(String(form.get("item_id") ?? ""));
    const store = encodeURIComponent(String(form.get("store_id") ?? ""));
    lookup.mutate(`/api/v1/inventory/${item}/${store}`);
  }

  function onCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const onHand = String(form.get("on_hand") ?? "");
    create.mutate({
      item_id: String(form.get("item_id") ?? ""),
      store_id: String(form.get("store_id") ?? ""),
      on_hand: onHand === "" ? null : Number(onHand),
      lead_time_days: Number(form.get("lead_time_days") ?? 0),
      safety_stock: Number(form.get("safety_stock") ?? 0),
      source: String(form.get("source") ?? "synthetic"),
      as_of: String(form.get("as_of") ?? ""),
    });
  }

  return (
    <>
      <PageTitle
        title="Inventory Intelligence"
        detail="The decision uses the source returned by the API. Synthetic rows are labeled. A missing row is not treated as zero stock."
      />
      <Surface>
        <form className="grid gap-4 md:grid-cols-3" onSubmit={onLookup}>
          <Field label="Item">
            <input className={controlClass} name="item_id" required />
          </Field>
          <Field label="Store">
            <input className={controlClass} name="store_id" required />
          </Field>
          <div className="md:self-end">
            <Button type="submit">Look up</Button>
          </div>
        </form>
        <div className="mt-4">
          {lookup.isPending ? <LoadingBlock label="Loading the inventory decision" /> : null}
          {lookupError ? <ErrorState error={lookupError} /> : null}
          {!decision && !lookup.isPending && !lookupError ? (
            <EmptyState title="No lookup yet" detail="Enter an item and a store to read the decision." />
          ) : null}
          {decision ? (
            <div className="space-y-2">
              <p className="rounded-md bg-amber-50 px-3 py-2 text-sm text-ink">{inventoryLabel(decision.source)}</p>
              <p>Status: {decision.status}</p>
              <p>Order quantity: {decision.order_quantity === null ? "not computed" : decision.order_quantity}</p>
              <p>{decision.reason}</p>
            </div>
          ) : null}
        </div>
      </Surface>
      <Surface className="mt-4">
        <h2 className="text-base font-semibold">Record a position</h2>
        {operate ? (
          <form className="mt-4 grid gap-4 md:grid-cols-3" onSubmit={onCreate}>
            <Field label="Item">
              <input className={controlClass} name="item_id" required />
            </Field>
            <Field label="Store">
              <input className={controlClass} name="store_id" required />
            </Field>
            <Field label="Source">
              <select className={controlClass} name="source" defaultValue="synthetic">
                <option value="synthetic">synthetic</option>
                <option value="recorded">recorded</option>
              </select>
            </Field>
            <Field label="On hand">
              <input className={controlClass} name="on_hand" type="number" min="0" step="any" />
            </Field>
            <Field label="Lead time days">
              <input className={controlClass} name="lead_time_days" type="number" defaultValue={7} />
            </Field>
            <Field label="Safety stock">
              <input className={controlClass} name="safety_stock" type="number" step="any" defaultValue={0} />
            </Field>
            <Field label="As of">
              <input className={controlClass} name="as_of" type="date" required />
            </Field>
            <div className="md:col-span-3">
              <p className="mb-3 text-sm text-slate">A synthetic source is stored and shown as synthetic inventory.</p>
              <Button type="submit" disabled={create.isPending}>
                Save position
              </Button>
            </div>
          </form>
        ) : (
          <p className="mt-3 text-sm text-slate">Recording a position requires an administrator or ML engineer.</p>
        )}
        {create.isError ? (
          <div className="mt-4">
            <ErrorState error={create.error} />
          </div>
        ) : null}
        {writeMessage ? <p className="mt-4 text-sm">{writeMessage}</p> : null}
      </Surface>
      {operate && <Replenishment admin={role === "administrator"} />}
    </>
  );
}
