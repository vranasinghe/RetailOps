"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { FormEvent, useState } from "react";

import { api } from "@/lib/api";
import { administrationAllowed } from "@/lib/access";
import type { AuditEvent, Page, UserRecord } from "@/lib/types";
import { Field, PageTitle, Pager, controlClass } from "@/components/page";
import { useDemoMode, useSession } from "@/components/shell";
import { Button } from "@/components/ui/button";
import { EmptyState, ErrorState, LoadingBlock, Surface } from "@/components/ui/states";

export default function SettingsPage() {
  const session = useSession();
  const demo = useDemoMode();
  const client = useQueryClient();
  const role = session.data?.role ?? "viewer";
  const admin = administrationAllowed(role, demo.data?.demo_mode === true);
  const [userOffset, setUserOffset] = useState(0);
  const [auditOffset, setAuditOffset] = useState(0);
  const users = useQuery({
    queryKey: ["users", userOffset],
    queryFn: () => api<Page<UserRecord>>(`/api/v1/users?limit=10&offset=${userOffset}`),
    enabled: admin,
  });
  const audit = useQuery({
    queryKey: ["audit", auditOffset],
    queryFn: () => api<Page<AuditEvent>>(`/api/v1/audit?limit=10&offset=${auditOffset}`),
    enabled: admin,
  });
  const create = useMutation({
    mutationFn: (body: { username: string; password: string; role: string }) =>
      api("/api/v1/users", { method: "POST", body: JSON.stringify(body) }),
    onSuccess: async () => {
      await client.invalidateQueries({ queryKey: ["users"] });
    },
  });

  function onCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    create.mutate({
      username: String(form.get("username") ?? ""),
      password: String(form.get("password") ?? ""),
      role: String(form.get("role") ?? "viewer"),
    });
    event.currentTarget.reset();
  }

  return (
    <>
      <PageTitle
        title="Settings"
        detail="Forecasting policy files stay on the server. This screen reads users and the audit log when the signed-in role is administrator."
      />
      <Surface>
        <h2 className="text-base font-semibold">Session</h2>
        <p className="mt-2 text-sm">
          {session.data?.username} · {session.data?.role}
        </p>
      </Surface>
      {!admin ? (
        <div className="mt-4">
          <EmptyState
            title="User administration is limited"
            detail="The users and audit endpoints require an administrator. The API enforces that rule."
          />
        </div>
      ) : (
        <div className="mt-4 grid gap-4">
          <Surface>
            <h2 className="text-base font-semibold">Users</h2>
            <form className="mt-4 grid gap-4 md:grid-cols-3" onSubmit={onCreate}>
              <Field label="Username">
                <input className={controlClass} name="username" required />
              </Field>
              <Field label="Password">
                <input className={controlClass} name="password" type="password" minLength={8} required />
              </Field>
              <Field label="Role">
                <select className={controlClass} name="role" defaultValue="viewer">
                  <option value="administrator">administrator</option>
                  <option value="ml_engineer">ml_engineer</option>
                  <option value="business_analyst">business_analyst</option>
                  <option value="viewer">viewer</option>
                </select>
              </Field>
              <div className="md:col-span-3">
                <Button type="submit">Create user</Button>
              </div>
            </form>
            {create.isError ? (
              <div className="mt-4">
                <ErrorState error={create.error} />
              </div>
            ) : null}
            <div className="mt-4">
              {users.isLoading ? <LoadingBlock label="Loading users" /> : null}
              {users.isError ? <ErrorState error={users.error} /> : null}
              {users.data && users.data.total === 0 ? (
                <EmptyState title="No users" detail="The user table is empty." />
              ) : null}
              {users.data && users.data.items.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {users.data.items.map((user) => (
                    <li key={user.id}>
                      {user.username} · {user.role}
                    </li>
                  ))}
                </ul>
              ) : null}
              {users.data ? (
                <Pager offset={users.data.offset} limit={users.data.limit} total={users.data.total} onPage={setUserOffset} />
              ) : null}
            </div>
          </Surface>
          <Surface>
            <h2 className="text-base font-semibold">Audit</h2>
            <div className="mt-4">
              {audit.isLoading ? <LoadingBlock label="Loading the audit log" /> : null}
              {audit.isError ? <ErrorState error={audit.error} /> : null}
              {audit.data && audit.data.total === 0 ? (
                <EmptyState title="No audit events" detail="The audit log has no rows." />
              ) : null}
              {audit.data && audit.data.items.length > 0 ? (
                <ul className="space-y-2 text-sm">
                  {audit.data.items.map((event) => (
                    <li key={event.id}>
                      {event.created_at} · {event.actor} · {event.action} · {event.target} · {event.outcome}
                    </li>
                  ))}
                </ul>
              ) : null}
              {audit.data ? (
                <Pager
                  offset={audit.data.offset}
                  limit={audit.data.limit}
                  total={audit.data.total}
                  onPage={setAuditOffset}
                />
              ) : null}
            </div>
          </Surface>
        </div>
      )}
    </>
  );
}
