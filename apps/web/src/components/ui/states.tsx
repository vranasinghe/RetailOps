import { ApiError } from "@/lib/api";

export function LoadingBlock({ label }: { label: string }) {
  return (
    <div role="status" aria-live="polite" className="space-y-3" aria-label={label}>
      <div className="h-4 w-40 animate-pulse rounded bg-line" />
      <div className="h-24 animate-pulse rounded-lg bg-line" />
    </div>
  );
}

export function EmptyState({ title, detail }: { title: string; detail: string }) {
  return (
    <div className="rounded-lg border border-dashed border-line bg-canvas px-4 py-8">
      <h2 className="text-base font-semibold text-ink">{title}</h2>
      <p className="mt-2 max-w-xl text-sm leading-6 text-slate">{detail}</p>
    </div>
  );
}

export function ErrorState({ error }: { error: unknown }) {
  const apiError = error instanceof ApiError ? error : null;
  return (
    <div role="alert" className="rounded-lg border border-red-200 bg-red-50 px-4 py-4">
      <h2 className="text-base font-semibold text-danger">The API returned an error</h2>
      <p className="mt-2 text-sm leading-6 text-ink">
        {apiError ? `${apiError.code}: ${apiError.message}` : "The request did not complete."}
      </p>
    </div>
  );
}

export function Surface({ children, className = "" }: { children: React.ReactNode; className?: string }) {
  return <section className={`rounded-lg border border-line bg-surface p-4 ${className}`}>{children}</section>;
}
