export function PageTitle({ title, detail }: { title: string; detail: string }) {
  return (
    <header className="mb-6 max-w-3xl">
      <h1 className="text-2xl font-semibold tracking-tight text-ink">{title}</h1>
      <p className="mt-2 text-sm leading-6 text-slate">{detail}</p>
    </header>
  );
}

export function Field({
  label,
  children,
}: {
  label: string;
  children: React.ReactNode;
}) {
  return (
    <label className="block text-sm font-medium text-ink">
      {label}
      <span className="mt-1 block font-normal">{children}</span>
    </label>
  );
}

export const controlClass =
  "mt-1 w-full rounded-md border border-line bg-white px-3 py-2 text-sm text-ink";

export function Pager({
  offset,
  limit,
  total,
  onPage,
}: {
  offset: number;
  limit: number;
  total: number;
  onPage: (offset: number) => void;
}) {
  const page = Math.floor(offset / limit) + 1;
  const pages = Math.max(1, Math.ceil(total / limit));
  return (
    <div className="mt-4 flex items-center justify-between text-sm text-slate">
      <p>
        Page {page} of {pages} · {total} records
      </p>
      <div className="flex gap-2">
        <button
          type="button"
          className="min-h-10 rounded-md border border-line bg-white px-3 disabled:opacity-50"
          disabled={offset === 0}
          onClick={() => onPage(Math.max(0, offset - limit))}
        >
          Previous
        </button>
        <button
          type="button"
          className="min-h-10 rounded-md border border-line bg-white px-3 disabled:opacity-50"
          disabled={offset + limit >= total}
          onClick={() => onPage(offset + limit)}
        >
          Next
        </button>
      </div>
    </div>
  );
}
