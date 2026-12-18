"use client";

import { useQuery } from "@tanstack/react-query";
import { useMemo, useState } from "react";

import { api } from "@/lib/api";
import type { DatasetRow, Page } from "@/lib/types";
import { PageTitle, Pager, controlClass } from "@/components/page";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

const LIMIT = 10;

export default function DataPage() {
  const [offset, setOffset] = useState(0);
  const [filter, setFilter] = useState("");
  const query = useQuery({
    queryKey: ["datasets", offset, LIMIT],
    queryFn: () => api<Page<DatasetRow>>(`/api/v1/datasets?limit=${LIMIT}&offset=${offset}`),
  });
  const visible = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    const items = query.data?.items ?? [];
    if (!needle) return items;
    return items.filter((row) => JSON.stringify(row).toLowerCase().includes(needle));
  }, [filter, query.data]);

  return (
    <>
      <PageTitle
        title="Data Management"
        detail="Rows are catalog reports. Missing-value and duplicate counts are not in this list response."
      />
      <Surface>
        <label className="block text-sm font-medium text-ink">
          Filter this page
          <input className={controlClass} value={filter} onChange={(event) => setFilter(event.target.value)} />
        </label>
        <p className="mt-2 text-sm text-slate">The filter runs in the browser on the current API page.</p>
        <div className="mt-4">
          {query.isLoading ? <LoadingBlock label="Loading datasets" /> : null}
          {query.isError ? <ErrorState error={query.error} /> : null}
          {query.data && query.data.total === 0 ? (
            <EmptyState title="No datasets" detail="The catalog returned no reports." />
          ) : null}
          {query.data && query.data.total > 0 && visible.length === 0 ? (
            <EmptyState title="No rows match this filter" detail="The current page has reports, and none match the text." />
          ) : null}
          {visible.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[40rem] text-left text-sm">
                <thead>
                  <tr className="border-b border-line text-slate">
                    <th className="py-2 pr-3 font-medium">Version</th>
                    <th className="py-2 pr-3 font-medium">Outcome</th>
                    <th className="py-2 pr-3 font-medium">Source</th>
                    <th className="py-2 pr-3 font-medium">Training</th>
                    <th className="py-2 font-medium">License</th>
                  </tr>
                </thead>
                <tbody>
                  {visible.map((row) => (
                    <tr key={row.dataset_version} className="border-b border-line">
                      <td className="py-2 pr-3">{row.dataset_version}</td>
                      <td className="py-2 pr-3">{row.outcome}</td>
                      <td className="py-2 pr-3">
                        {row.source}
                        {/synthetic/i.test(row.source) ? (
                          <span className="mt-1 block text-amber-800">Synthetic dataset. This is not the M5 file.</span>
                        ) : null}
                      </td>
                      <td className="py-2 pr-3">{row.training_allowed ? "allowed" : "blocked"}</td>
                      <td className="py-2">{row.license_note}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : null}
          {query.data ? (
            <Pager offset={query.data.offset} limit={query.data.limit} total={query.data.total} onPage={setOffset} />
          ) : null}
        </div>
      </Surface>
    </>
  );
}
