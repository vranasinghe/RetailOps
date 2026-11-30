"use client";

import { FormEvent, useState, useSyncExternalStore } from "react";
import { useQuery } from "@tanstack/react-query";
import { useRouter } from "next/navigation";

import { api, storeCsrf } from "@/lib/api";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/states";

export default function LoginPage() {
  const router = useRouter();
  const [error, setError] = useState<unknown>(null);
  const [pending, setPending] = useState(false);
  const ready = useSyncExternalStore(
    () => () => {},
    () => true,
    () => false,
  );
  const demo = useQuery({
    queryKey: ["demo-mode"],
    queryFn: () => api<{ demo_mode: boolean }>("/api/v1/auth/demo"),
    retry: false,
  });

  async function enterDemo() {
    setPending(true);
    setError(null);
    try {
      const result = await api<{ csrf_token: string }>("/api/v1/auth/demo", { method: "POST" });
      storeCsrf(result.csrf_token);
      router.replace("/");
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  async function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setPending(true);
    setError(null);
    try {
      const result = await api<{ csrf_token: string }>("/api/v1/auth/login", {
        method: "POST",
        body: JSON.stringify({
          username: String(form.get("username") ?? ""),
          password: String(form.get("password") ?? ""),
        }),
      });
      storeCsrf(result.csrf_token);
      router.replace("/");
    } catch (caught) {
      setError(caught);
    } finally {
      setPending(false);
    }
  }

  return (
    <main id="main" className="mx-auto flex min-h-screen max-w-md flex-col justify-center px-4">
      <h1 className="text-2xl font-semibold text-ink">Sign in</h1>
        <p className="mt-2 text-sm leading-6 text-slate">
          The session cookie is issued by the API. This form does not store the password.
        </p>
        {demo.data?.demo_mode ? (
          <p className="mt-3 text-sm leading-6 text-slate">
            The demonstration session is a viewer. It can open the console and cannot change records.
          </p>
        ) : null}
      <form
        method="post"
        data-hydrated={ready ? "yes" : "no"}
        className="mt-6 space-y-4 rounded-lg border border-line bg-surface p-5"
        onSubmit={onSubmit}
      >
        <label className="block text-sm font-medium" htmlFor="username">
          Username
          <input id="username" name="username" autoComplete="username" required className="mt-1 w-full rounded-md border border-line px-3 py-2" />
        </label>
        <label className="block text-sm font-medium" htmlFor="password">
          Password
          <input
            id="password"
            name="password"
            type="password"
            autoComplete="current-password"
            required
            className="mt-1 w-full rounded-md border border-line px-3 py-2"
          />
        </label>
        <Button type="submit" disabled={pending}>
          {pending ? "Signing in" : "Sign in"}
        </Button>
        {demo.data?.demo_mode ? (
          <Button type="button" tone="quiet" disabled={pending} onClick={() => void enterDemo()}>
            Enter the read-only demonstration
          </Button>
        ) : null}
        {error ? <ErrorState error={error} /> : null}
      </form>
    </main>
  );
}
