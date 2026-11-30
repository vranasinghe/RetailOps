"use client";

import { useQuery } from "@tanstack/react-query";

import { api } from "@/lib/api";
import type { ModelList } from "@/lib/types";
import { PageTitle } from "@/components/page";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

export default function RegistryPage() {
  const models = useQuery({ queryKey: ["models"], queryFn: () => api<ModelList>("/api/v1/models") });
  return (
    <>
      <PageTitle
        title="Model Registry"
        detail="Versions, aliases, and the champion pointer come from the registry response. Scores are not attached to this list."
      />
      <Surface>
        {models.isLoading ? <LoadingBlock label="Loading model versions" /> : null}
        {models.isError ? <ErrorState error={models.error} /> : null}
        {models.data ? (
          <div className="space-y-4">
            <p>
              Model {models.data.model_name}. Champion version:{" "}
              {models.data.champion_version ?? "none"}.
            </p>
            {models.data.items.length === 0 ? (
              <EmptyState title="No model versions" detail="The registry returned no versions for this model." />
            ) : (
              <ul className="space-y-2 text-sm">
                {models.data.items.map((item) => (
                  <li key={item.version}>
                    Version {item.version} · aliases {item.aliases.length ? item.aliases.join(", ") : "none"} · run{" "}
                    {item.run_id || "not recorded"}
                  </li>
                ))}
              </ul>
            )}
          </div>
        ) : null}
      </Surface>
    </>
  );
}
