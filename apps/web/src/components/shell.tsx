"use client";

import { useQuery, useQueryClient, useIsFetching } from "@tanstack/react-query";
import { z } from "zod";
import {
  Activity,
  Boxes,
  ChartNoAxesCombined,
  ChartLine,
  Database,
  FlaskConical,
  LayoutDashboard,
  Library,
  LogOut,
  Menu,
  Rocket,
  Settings,
  Workflow,
  X,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useState } from "react";

import { api, clearCsrf } from "@/lib/api";
import type { SessionUser } from "@/lib/types";
import { Button } from "@/components/ui/button";

const NAV = [
  { href: "/", label: "Overview", icon: LayoutDashboard },
  { href: "/forecasts", label: "Demand Forecasts", icon: ChartLine },
  { href: "/inventory", label: "Inventory Intelligence", icon: Boxes },
  { href: "/impact", label: "Business Impact", icon: ChartNoAxesCombined },
  { href: "/data", label: "Data Management", icon: Database },
  { href: "/pipelines", label: "ML Pipelines", icon: Workflow },
  { href: "/experiments", label: "Experiments", icon: FlaskConical },
  { href: "/registry", label: "Model Registry", icon: Library },
  { href: "/monitoring", label: "Monitoring", icon: Activity },
  { href: "/deployments", label: "Deployments", icon: Rocket },
  { href: "/settings", label: "Settings", icon: Settings },
];

const sessionSchema = z.object({
  username: z.string(),
  role: z.string(),
});

const demoSchema = z.object({
  demo_mode: z.boolean(),
});

export function useSession() {
  return useQuery({
    queryKey: ["session"],
    queryFn: async () => sessionSchema.parse(await api("/api/v1/auth/me")),
    retry: false,
  });
}

export function useDemoMode() {
  return useQuery({
    queryKey: ["demo-mode"],
    queryFn: async () => demoSchema.parse(await api("/api/v1/auth/demo")),
    staleTime: 60_000,
  });
}

function NavLinks({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  return (
    <ul className="space-y-1">
      {NAV.map((item) => {
        const active = pathname === item.href;
        const Icon = item.icon;
        return (
          <li key={item.href}>
            <Link
              href={item.href}
              aria-current={active ? "page" : undefined}
              onClick={onNavigate}
              className={`flex min-h-10 items-center gap-3 rounded-md px-3 text-sm ${
                active ? "bg-white/10 text-white" : "text-[#E2E8F0] hover:bg-white/5"
              }`}
            >
              <Icon aria-hidden="true" size={16} />
              {item.label}
            </Link>
          </li>
        );
      })}
    </ul>
  );
}

export function Shell({ user, children }: { user: SessionUser; children: React.ReactNode }) {
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const demo = useDemoMode();
  const client = useQueryClient();
  const fetching = useIsFetching();
  const [checked, setChecked] = useState("");
  const path = usePathname();

  async function logout() {
    await api("/api/v1/auth/logout", { method: "POST" });
    clearCsrf();
    router.replace("/login");
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[16rem_1fr]">
      <aside className="hidden bg-navy text-[#E2E8F0] md:flex md:flex-col md:px-4 md:py-6">
        <p className="px-3 text-base font-semibold text-white">RetailOps</p>
        <p className="mt-1 px-3 text-xs text-[#94A3B8]">Signed in as {user.username}</p>
        <p className="mb-6 px-3 text-xs text-[#94A3B8]">{user.role}</p>
        <nav aria-label="Primary">
          <NavLinks />
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex flex-wrap items-center justify-between gap-2 border-b border-line bg-surface px-4 py-3 md:px-8">
          <div className="flex items-center gap-3">
            <button
              type="button"
              className="inline-flex min-h-10 min-w-10 items-center justify-center rounded-md border border-line md:hidden"
              aria-expanded={open}
              aria-controls="mobile-nav"
              onClick={() => setOpen((value) => !value)}
            >
              {open ? <X size={18} /> : <Menu size={18} />}
              <span className="sr-only">{open ? "Close navigation" : "Open navigation"}</span>
            </button>
            <p className="text-sm text-slate">
              {user.username}<span className="hidden sm:inline"> · {user.role}</span>
            </p>
          </div>
          {path !== "/impact" && <div className="ml-auto flex items-center gap-2 text-xs text-slate">
            <span className="hidden md:inline" role="status">{checked}</span>
            <Button tone="quiet" disabled={fetching > 0} onClick={async () => {
              setChecked("Refreshing");
              try {
                await client.refetchQueries({ type: "active", predicate: q => !q.isDisabled() }, { throwOnError: true });
                setChecked("API refreshed " + new Date().toLocaleTimeString());
              } catch { setChecked("Refresh incomplete"); }
            }}>Refresh</Button>
          </div>}
          <Button tone="quiet" onClick={() => void logout()}>
            <LogOut size={16} aria-hidden="true" />
            <span className="ml-2">Sign out</span>
          </Button>
        </header>
        {demo.data?.demo_mode ? (
          <p role="status" className="border-b border-line bg-[#0B1F33] px-4 py-3 text-sm leading-6 text-white md:px-8">
            Read-only demonstration. This session can view the console. It cannot change data, start a pipeline, or move a model alias.
          </p>
        ) : null}
        {open ? (
          <nav id="mobile-nav" aria-label="Primary" className="bg-navy px-4 py-4 text-[#E2E8F0] md:hidden">
            <NavLinks onNavigate={() => setOpen(false)} />
          </nav>
        ) : null}
        <main id="main" className="px-4 py-6 md:px-8 md:py-8">{children}</main>
      </div>
    </div>
  );
}
