"use client";

import { useMutation, useQuery } from "@tanstack/react-query";
import { FormEvent, useState } from "react";
import { api } from "@/lib/api";
import { controlClass, Field } from "@/components/page";
import { Button } from "@/components/ui/button";
import { ErrorState, Surface } from "@/components/ui/states";

const base = "/api/v1/replenishment";
const queue = base + "/recommendations";
const amount = (value: number) => (value / 100).toFixed(2);
type Option = {
  quantity: number;
  feasible: boolean;
  expected_cost: number;
  expected_lost: number;
  expected_spoilage: number;
  reasons: string[];
};
type Result = {
  status: string;
  item_id: string;
  store_id: string;
  inventory_position: number;
  reorder_point: number;
  safety_stock: number;
  explanation: string;
  comparisons: Record<string, Option | null>;
  quantity: number | null;
  expected_cost: number;
  purchase_cost: number;
  source: string;
  model_version: string;
  data_timestamp: string;
};
type RecordRow = {
  id: string;
  revision: number;
  state: string;
  decision: Result;
  expires_at: string;
  snapshot: unknown;
  changes: {actor: string; state: string; quantity: number; note?: string}[];
};

function numberField(name: string, label: string, initial: number, min = 0, max = 100000, step = 1) {
  return <Field key={name} label={label}>
    <input type="number" className={controlClass} name={name} defaultValue={initial}
      min={min} max={max} step={step} required />
  </Field>;
}

export function scenario(form: FormData) {
  const n = (key: string) => Number(form.get(key));
  const date = new Date().toISOString().slice(0,10);
  const due = new Date(Date.parse(date) + 86400000 * n("due")).toISOString().slice(0,10);
  const expiry = new Date(Date.parse(date) + 86400000 * n("expires")).toISOString().slice(0,10);
  return {
    source: "simulated", as_of: date, model_version: "manual-scenario",
    item_id: form.get("item"), store_id: form.get("store"), on_hand: n("stock"),
    reserved: n("reserved"), backorders: n("backorders"),
    review: form.get("review"), review_days: n("review_days"), fixed_safety: n("fixed"),
    service_level: n("service")/100, forecast_sd: n("deviation"),
    daily_forecast: Array(n("lead") + n("review_days")).fill(n("daily")),
    supplier: {supplier_id:"scenario", lead_days:n("lead"),lead_sd:n("lead_sd"),minimum:n("minimum"),
      maximum:n("maximum"), pack:n("pack"), available:!form.has("closed")},
    budget: Math.round(n("budget")*100), capacity:n("capacity"),
    costs:{unit:Math.round(n("cost")*100),ordering:Math.round(n("fee")*100),
      holding_daily:Math.round(n("holding")*100),lost_margin:Math.round(n("margin")*100)},
    orders: n("incoming") ? [{po_id:"incoming",ordered:n("incoming"),due,expires:n("shelf")?expiry:null}] : [],
    shelf_days:n("shelf") || null,
    lots:n("shelf") && n("stock") ? [{batch_id:"opening",units:n("stock"),expires:expiry}] : [],
  };
}

function Comparison({result}: {result: Result}) {
  return <div className="mt-5 space-y-3 text-sm" aria-live="polite">
    <h3 className="text-base font-semibold">{result.quantity === null ? result.status.replaceAll("_"," ") :
      result.quantity === 0 ? "No order needed" : "Recommend " + result.quantity + " units"}</h3>
    <p className="tabular-nums">Inventory position {result.inventory_position} · Reorder point {result.reorder_point.toFixed(1)} · Safety stock {result.safety_stock.toFixed(1)}</p>
    <p>{result.explanation}</p>
    {result.quantity !== null && <p className="font-medium tabular-nums">Purchase {amount(result.purchase_cost)} · Expected cost {amount(result.expected_cost)}</p>}
    <div className="overflow-x-auto">
      <table className="w-full text-left tabular-nums">
        <caption className="pb-2 text-left text-xs text-slate">Same demand assumptions across policies. Quantities include pack rounding.</caption>
        <thead><tr>{["Policy","Units","Cost","Lost units","Spoilage","Checks"].map(x=>
          <th key={x} className="whitespace-nowrap border-b border-line py-2 pr-4">{x}</th>)}</tr></thead>
        <tbody>{Object.entries(result.comparisons).map(([key,row])=>row &&
          <tr key={key} className="border-b border-line">
            <th className="whitespace-nowrap py-2 pr-4 font-medium capitalize">{key.replaceAll("_"," ")}</th>
            <td>{row.quantity}</td><td className="pr-4">{amount(row.expected_cost)}</td>
            <td>{row.expected_lost.toFixed(1)}</td><td>{row.expected_spoilage.toFixed(1)}</td>
            <td className={row.feasible?"text-success":"text-danger"}>{row.feasible?"Within limits":row.reasons.join(", ")}</td>
          </tr>)}</tbody>
      </table>
    </div>
  </div>;
}

function ReviewRow({row,admin,reload}: {row:RecordRow;admin:boolean;reload:()=>void}) {
  const [note,setNote]=useState("");
  const [quantity,setQuantity]=useState(String(row.decision.quantity));
  const review=useMutation({
    mutationFn:(action:string)=>api<RecordRow>(queue+"/"+row.id+"/review",{
      method:"POST",body:JSON.stringify({revision:row.revision,action,note,
        quantity:action==="modify"?Number(quantity):null})}),
    onSuccess:reload,
  });
  const d=row.decision;
  return <details className="border-t border-line py-3 text-sm">
    <summary className="cursor-pointer break-words font-medium">{d.item_id} / {d.store_id} · {d.quantity} units · {row.state} · {d.source}</summary>
    <p className="mt-3 text-slate">{d.data_timestamp} · {d.model_version} · Review by {new Date(row.expires_at).toLocaleString()}</p>
    <Comparison result={d}/>
    <details className="my-3"><summary className="cursor-pointer">Planning inputs in minor currency units</summary>
      <pre className="max-h-64 overflow-auto bg-canvas p-3 text-xs">{JSON.stringify(row.snapshot,null,2)}</pre></details>
    <ol>{row.changes.map((change,i)=><li className="break-words" key={i}>{change.actor} · {change.state} · {change.quantity} units {change.note}</li>)}</ol>
    {admin && ["pending","modified"].includes(row.state) && <div className="mt-3 space-y-3">
      <Field label="Review note"><input className={controlClass} value={note} maxLength={500} onChange={e=>setNote(e.target.value)}/></Field>
      <Field label="Proposed quantity"><input className={controlClass} type="number" min={1} value={quantity} onChange={e=>setQuantity(e.target.value)}/></Field>
      <div className="flex flex-wrap gap-2">{["modify","approve","reject","expire"].map(action=>
        <Button key={action} tone={action==="approve"?"primary":action==="reject"?"danger":"quiet"}
          disabled={!note.trim()||review.isPending||(action==="modify"? !Number.isInteger(Number(quantity))||Number(quantity)<1||Number(quantity)===d.quantity : action==="approve"&&Number(quantity)!==d.quantity)}
          onClick={()=>review.mutate(action)}>{action==="modify"?"Save change":action==="approve"?"Approve "+d.quantity+" units":action==="reject"?"Reject":"Expire"}</Button>)}</div>
    </div>}
    {review.isError && <ErrorState error={review.error}/>}
  </details>;
}

export function Replenishment({admin}: {admin:boolean}) {
  const [offset,setOffset]=useState(0);
  const [snapshot,setSnapshot]=useState<ReturnType<typeof scenario> | null>(null);
  const records=useQuery({queryKey:["replenishment",offset],queryFn:()=>api<RecordRow[]>(queue+"?limit=10&offset="+offset),retry:false});
  const preview=useMutation({mutationFn:(body:ReturnType<typeof scenario>)=>api<Result>(base+"/preview",{method:"POST",body:JSON.stringify(body)})});
  const save=useMutation({mutationFn:()=>api<RecordRow>(queue,{method:"POST",body:JSON.stringify(snapshot)}),
    onSuccess:()=>{setOffset(0);void records.refetch();}});
  function submit(event:FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const data=scenario(new FormData(event.currentTarget));
    setSnapshot(data);
    save.reset();
    preview.mutate(data);
  }
  return <>
    <Surface className="mt-4">
      <h2 className="text-base font-semibold">Compare replenishment policies</h2>
      <p className="mt-1 text-sm text-slate">Simulated scenario · Enter daily units and costs in one currency. Approvals stay in RetailOps. No orders are sent.</p>
      <form className="mt-4 space-y-4" onSubmit={submit} onChange={()=>{setSnapshot(null);preview.reset();save.reset();}}>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Scenario item"><input name="item" className={controlClass} required maxLength={64}/></Field>
          <Field label="Scenario store"><input name="store" className={controlClass} required maxLength={64}/></Field>
          {numberField("stock","On hand",24)}
          {numberField("daily","Daily demand",6,0,100000,.1)}
          {numberField("lead","Lead time (days)",3,0,45)}
          {numberField("review_days","Review interval (days)",7,1,45)}
          {numberField("cost","Unit cost",5,0,100000,.01)}
          {numberField("budget","Order budget",500,0,10000000,.01)}
        </div>
        <details><summary className="cursor-pointer text-sm font-medium">Supplier, stock and service assumptions</summary>
          <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <Field label="Review policy"><select name="review" className={controlClass}><option value="periodic">Periodic</option><option value="continuous">Continuous</option></select></Field>
            {numberField("service","Service target (%)",95,50,99.9,.1)}
            {numberField("deviation","Daily forecast deviation",2,0,100000,.1)}
            {numberField("lead_sd","Lead deviation (days)",1,0,89,.1)}
            {numberField("incoming","Outstanding units",0)}
            {numberField("due","Delivery in days",2,1,365)}
            {numberField("reserved","Reserved outside backlog",0)}
            {numberField("backorders","Backorders",0)}
            {numberField("pack","Case pack",6,1)}
            {numberField("minimum","Supplier minimum",12)}
            {numberField("maximum","Supplier maximum",500)}
            {numberField("capacity","Storage capacity (units)",300)}
            {numberField("fixed","Baseline safety stock",5)}
            {numberField("fee","Ordering fee",10,0,100000,.01)}
            {numberField("holding","Daily holding per unit",.05,0,100000,.01)}
            {numberField("margin","Lost margin per unit",8,0,100000,.01)}
            {numberField("shelf","New shelf days (0 disables)",0,0,365)}
            {numberField("expires","Existing and incoming stock expires in days",7,1,365)}
            <label className="self-end text-sm"><input type="checkbox" name="closed"/> Supplier unavailable</label>
          </div>
        </details>
        <Button type="submit" disabled={preview.isPending||save.isPending}>Compare policies</Button>
      </form>
      {preview.isError && <ErrorState error={preview.error}/>}
      {snapshot && preview.data && <Comparison result={preview.data}/>}
      {snapshot && preview.data?.status==="recommended" && <Button className="mt-4" disabled={save.isPending||save.isSuccess} onClick={()=>save.mutate()}>{save.isSuccess?"Saved for review":"Save for review"}</Button>}
      {save.isError && <ErrorState error={save.error}/>}
    </Surface>
    <Surface className="mt-4">
      <div className="mb-3 flex items-center justify-between"><h2 className="text-base font-semibold">Recommendation history</h2><Button tone="quiet" onClick={()=>void records.refetch()}>Refresh</Button></div>
      {records.isPending && <p role="status">Loading recommendations…</p>}
      {records.isError && <ErrorState error={records.error}/>}
      {records.data?.length===0 && <p className="text-sm text-slate">No recommendations on this page.</p>}
      {records.data?.map(row=><ReviewRow key={row.id+":"+row.revision} row={row} admin={admin} reload={()=>void records.refetch()}/>)}
      { (offset>0 || records.data?.length===10) && <div className="flex gap-2">
        <Button tone="quiet" disabled={!offset} onClick={()=>setOffset(offset-10)}>Previous</Button>
        <Button tone="quiet" disabled={records.data?.length!==10} onClick={()=>setOffset(offset+10)}>Next</Button>
      </div>}
    </Surface>
  </>;
}
