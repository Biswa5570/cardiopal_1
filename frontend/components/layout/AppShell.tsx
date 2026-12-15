"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import {
  Activity,
  Bell,
  CheckSquare,
  ClipboardCheck,
  Clock,
  FileText,
  GitBranch,
  HeartPulse,
  LayoutDashboard,
  Menu,
  Search,
  Settings,
  ShieldAlert,
  Users,
  Wifi,
  WifiOff,
  X,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { api } from "@/services/api";
import { useAppStore } from "@/stores/appStore";
import { useRealtimeUpdates } from "@/hooks/useRealtimeUpdates";
import { DemoRoleKey } from "@/types";

const NAV_ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard },
  { href: "/events", label: "Live Event Monitor", icon: Activity },
  { href: "/patients", label: "Patients", icon: Users },
  { href: "/timeline", label: "Patient Timeline", icon: Clock },
  { href: "/agents", label: "Agent Workspace", icon: GitBranch },
  { href: "/reports", label: "Clinical Reports", icon: FileText },
  { href: "/review", label: "Review & Approvals", icon: ClipboardCheck },
  { href: "/tasks", label: "Workflow Tasks", icon: CheckSquare },
  { href: "/audit", label: "Audit & Observability", icon: ShieldAlert },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);
  const [nowText, setNowText] = useState("");
  const { demoUserKey, setDemoUserKey, wsConnected, globalSearch, setGlobalSearch } = useAppStore();

  useRealtimeUpdates();

  useEffect(() => {
    const updateClock = () =>
      setNowText(
        new Date().toLocaleString(undefined, {
          month: "short",
          day: "numeric",
          hour: "2-digit",
          minute: "2-digit",
        })
      );
    updateClock();
    const timer = setInterval(updateClock, 30000);
    return () => clearInterval(timer);
  }, []);

  const { data: sysStatus } = useQuery({
    queryKey: ["system-status"],
    queryFn: api.getSystemStatus,
    refetchInterval: 15000,
  });

  const awaitingReviewCount = sysStatus?.metrics?.awaiting_review ?? 0;
  const aiModeLabel = sysStatus?.integrations?.llm_provider?.mode_label ?? "Demo AI Mode";

  const handleGlobalSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!globalSearch.trim()) return;
    if (globalSearch.toUpperCase().startsWith("EVT-")) {
      router.push(`/events?event=${encodeURIComponent(globalSearch.trim().toUpperCase())}`);
    } else {
      router.push("/patients");
    }
  };

  return (
    <div className="flex min-h-screen bg-[#F8FAFC] text-slate-800">
      {/* Mobile Sidebar Overlay */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 bg-slate-900/40 lg:hidden" onClick={() => setMobileOpen(false)} />
      )}

      {/* Persistent Sidebar */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-50 flex w-64 flex-col border-r border-slate-200 bg-[#0F2942] text-slate-100 transition-transform lg:static lg:translate-x-0",
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        )}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-700/60 px-5">
          <Link href="/dashboard" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-500 text-white shadow">
              <HeartPulse className="h-5 w-5" />
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-white">CardioPal</span>
              <p className="text-[10px] font-medium uppercase tracking-wider text-teal-300">
                Clinical Agent Ops
              </p>
            </div>
          </Link>
          <button
            type="button"
            className="rounded p-1 text-slate-300 hover:bg-slate-800 lg:hidden"
            onClick={() => setMobileOpen(false)}
            aria-label="Close navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 overflow-y-auto px-3 py-4">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || pathname.startsWith(`${item.href}/`);
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={cn(
                  "flex items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors",
                  active
                    ? "bg-teal-600/90 text-white shadow-sm"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                )}
              >
                <span className="flex items-center gap-3">
                  <Icon className="h-4 w-4 shrink-0" />
                  <span>{item.label}</span>
                </span>
                {item.href === "/review" && awaitingReviewCount > 0 && (
                  <span className="rounded-full bg-amber-400 px-2 py-0.5 text-[11px] font-bold text-slate-900">
                    {awaitingReviewCount}
                  </span>
                )}
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-700/60 p-4 text-[11px] text-slate-300">
          <div className="rounded-lg border border-amber-400/30 bg-amber-500/10 p-2.5 text-amber-200">
            <p className="font-semibold">Simulation Only</p>
            <p className="mt-0.5 leading-relaxed text-amber-100/80">
              Synthetic patients & telemetry. Not a certified medical device or diagnostic tool.
            </p>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navigation Bar */}
        <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
          <div className="flex h-16 items-center justify-between gap-3 px-4 lg:px-6">
            <div className="flex items-center gap-3">
              <button
                type="button"
                className="rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50 lg:hidden"
                onClick={() => setMobileOpen(true)}
                aria-label="Open navigation"
              >
                <Menu className="h-4 w-4" />
              </button>

              <form onSubmit={handleGlobalSearchSubmit} className="relative hidden sm:block">
                <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                <input
                  type="text"
                  value={globalSearch}
                  onChange={(e) => setGlobalSearch(e.target.value)}
                  placeholder="Search patient ID, name, or EVT-..."
                  className="h-9 w-64 rounded-lg border border-slate-200 bg-slate-50 pl-9 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-teal-500 focus:bg-white focus:outline-none md:w-80"
                />
              </form>
            </div>

            <div className="flex items-center gap-2.5">
              {/* Persistent Simulation Mode Pill */}
              <span
                data-testid="simulation-mode-indicator"
                className="hidden items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 md:inline-flex"
              >
                <span className="h-2 w-2 rounded-full bg-amber-500" />
                SIMULATION MODE
              </span>

              {/* AI Mode Badge */}
              <span className="hidden rounded-full border border-slate-200 bg-slate-50 px-2.5 py-1 text-xs font-medium text-slate-700 xl:inline-flex">
                {aiModeLabel}
              </span>

              {/* WebSocket Status */}
              <span
                title={wsConnected ? "Live WebSocket Connected" : "Using REST Polling Fallback"}
                className={cn(
                  "inline-flex items-center gap-1 rounded-full border px-2.5 py-1 text-xs font-medium",
                  wsConnected
                    ? "border-emerald-200 bg-emerald-50 text-emerald-700"
                    : "border-slate-200 bg-slate-100 text-slate-600"
                )}
              >
                {wsConnected ? <Wifi className="h-3.5 w-3.5" /> : <WifiOff className="h-3.5 w-3.5" />}
                <span className="hidden sm:inline">{wsConnected ? "Live" : "Polling"}</span>
              </span>

              {/* Notifications Link */}
              <Link
                href="/review"
                className="relative rounded-lg border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
                title="Pending Human Reviews"
              >
                <Bell className="h-4 w-4" />
                {awaitingReviewCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-amber-500 text-[10px] font-bold text-white">
                    {awaitingReviewCount}
                  </span>
                )}
              </Link>

              {/* Demo Role Switcher */}
              <select
                aria-label="Demo User Role"
                value={demoUserKey}
                onChange={(e) => setDemoUserKey(e.target.value as DemoRoleKey)}
                className="h-9 rounded-lg border border-slate-200 bg-slate-50 px-2.5 text-xs font-medium text-slate-700 focus:border-teal-500 focus:outline-none"
              >
                <option value="reviewer">Dr. Marcus Chen (Reviewer)</option>
                <option value="clinician">Dr. Elena Vance (Clinician)</option>
                <option value="admin">Alex Morgan (Admin)</option>
                <option value="observer">Samira Patel (Observer)</option>
              </select>

              <span className="hidden text-xs text-slate-500 lg:inline">{nowText}</span>
            </div>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6">{children}</main>
      </div>
    </div>
  );
}
