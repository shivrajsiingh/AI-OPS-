"use client";

import React, { useEffect } from "react";
import {
  Activity,
  AlertOctagon,
  BarChart3,
  Bell,
  Bot,
  Brain,
  CheckSquare,
  FileSearch,
  GitBranch,
  HelpCircle,
  LayoutDashboard,
  LogOut,
  Network,
  Plug,
  RotateCcw,
  Search,
  Settings,
  Shield,
  Target,
} from "lucide-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import type { NavSection, Project } from "@/types";
import { StatusBadge } from "@/components/ui/Primitives";
import {
  DemoOnboarding,
  TOUR_STEPS,
  type OnboardingState,
} from "@/components/onboarding/DemoOnboarding";

const NAV_ITEMS: Array<{ id: NavSection; label: string; icon: React.ComponentType<any> }> = [
  { id: "command-center", label: "Command Center", icon: LayoutDashboard },
  { id: "agent-workspace", label: "AI Agent Workspace", icon: Bot },
  { id: "infrastructure", label: "Infrastructure", icon: Network },
  { id: "observability", label: "Observability", icon: Activity },
  { id: "incidents", label: "Incidents", icon: AlertOctagon },
  { id: "deployments", label: "Deployments", icon: GitBranch },
  { id: "security", label: "Security Center", icon: Shield },
  { id: "sre", label: "SRE Intelligence", icon: Target },
  { id: "remediation", label: "Remediation", icon: CheckSquare },
  { id: "analytics", label: "Analytics", icon: BarChart3 },
  { id: "memory", label: "Operational Memory", icon: Brain },
  { id: "integrations", label: "Integrations", icon: Plug },
  { id: "audit", label: "Audit Center", icon: FileSearch },
  { id: "settings", label: "Settings", icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const {
    token,
    user,
    organizations,
    activeOrgId,
    projects,
    activeProjectId,
    environmentFilter,
    activeSection,
    globalSearch,
    setActiveOrgId,
    setProjects,
    setActiveProjectId,
    setEnvironmentFilter,
    setActiveSection,
    setGlobalSearch,
    logout,
  } = useAppStore();

  const queryClient = useQueryClient();

  const { data: fetchedProjects } = useQuery<Project[]>({
    queryKey: ["projects", activeOrgId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects`, { token }),
    enabled: !!token && !!activeOrgId,
  });

  useEffect(() => {
    if (fetchedProjects) {
      setProjects(fetchedProjects);
    }
  }, [fetchedProjects, setProjects]);

  const activeOrg = organizations.find((o) => o.id === activeOrgId);
  const activeProject = projects.find((p) => p.id === activeProjectId);

  const { data: onboarding } = useQuery<OnboardingState>({
    queryKey: ["demo-onboarding", token, activeOrgId],
    queryFn: () => apiFetch("/auth/onboarding", { token }),
    enabled: !!token && !!activeOrg?.is_demo,
  });

  async function updateOnboarding(
    status: OnboardingState["status"],
    current_step: number
  ) {
    if (!token) return;
    await apiFetch("/auth/onboarding", {
      method: "PATCH",
      token,
      body: JSON.stringify({ status, current_step }),
    });
    await queryClient.invalidateQueries({ queryKey: ["demo-onboarding"] });
  }

  const highlightedSection =
    activeOrg?.is_demo &&
    onboarding?.eligible &&
    onboarding.status === "in_progress"
      ? TOUR_STEPS.find((s) => s.step === onboarding.current_step)?.section
      : null;

  async function handleDemoReset() {
    if (!activeOrgId || !activeProjectId || !token) return;
    await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/demo/reset`, {
      method: "POST",
      token,
    });
    queryClient.invalidateQueries();
  }

  return (
    <div className="min-h-screen bg-[#090c10] text-slate-100 flex">
      {/* Left Sidebar */}
      <aside className="w-60 shrink-0 border-r border-[#222b38] bg-[#0c1016] flex flex-col">
        <div className="h-14 px-4 border-b border-[#222b38] flex items-center justify-between">
          <div className="flex items-center gap-2">
            <div className="h-6 w-6 rounded bg-blue-600 flex items-center justify-center text-xs font-bold text-white">
              AO
            </div>
            <span className="text-sm font-semibold tracking-tight text-slate-100">
              AI OPS
            </span>
          </div>
          {activeOrg?.is_demo && <StatusBadge status="demo" label="DEMO" />}
        </div>

        <nav className="flex-1 overflow-y-auto p-2 space-y-0.5">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = activeSection === item.id;
            const spotlight = highlightedSection === item.id;
            return (
              <button
                key={item.id}
                type="button"
                data-testid={`nav-${item.id}`}
                onClick={() => setActiveSection(item.id)}
                className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-md text-xs font-medium transition ${
                  spotlight
                    ? "bg-blue-500/15 text-blue-200 border border-blue-500 ring-1 ring-blue-500/60"
                    : active
                    ? "bg-[#161d28] text-slate-100 border border-[#2a3546]"
                    : "text-slate-400 hover:text-slate-200 hover:bg-[#11161f] border border-transparent"
                }`}
              >
                <Icon className={`h-4 w-4 ${active ? "text-blue-400" : "text-slate-500"}`} />
                <span>{item.label}</span>
              </button>
            );
          })}
        </nav>

        <div className="p-3 border-t border-[#222b38] text-[11px] text-slate-400">
          <div className="truncate font-medium text-slate-200">{user?.full_name}</div>
          <div className="truncate">{user?.email}</div>
        </div>
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Navigation */}
        <header className="h-14 border-b border-[#222b38] bg-[#0c1016] px-4 flex items-center justify-between gap-4">
          <div className="flex items-center gap-2.5 min-w-0">
            <select
              aria-label="Organization selector"
              value={activeOrgId || ""}
              onChange={(e) => setActiveOrgId(e.target.value)}
              className="rounded-md border border-[#222b38] bg-[#0f141c] px-2.5 py-1.5 text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
            >
              {organizations.map((org) => (
                <option key={org.id} value={org.id}>
                  {org.name}
                </option>
              ))}
            </select>

            <span className="text-slate-600">/</span>

            <select
              aria-label="Project selector"
              value={activeProjectId || ""}
              onChange={(e) => setActiveProjectId(e.target.value)}
              className="rounded-md border border-[#222b38] bg-[#0f141c] px-2.5 py-1.5 text-xs text-slate-200 focus:border-blue-500 focus:outline-none"
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </select>

            <select
              aria-label="Environment selector"
              value={environmentFilter}
              onChange={(e) => setEnvironmentFilter(e.target.value)}
              className="rounded-md border border-[#222b38] bg-[#0f141c] px-2 py-1.5 text-xs text-slate-300 focus:border-blue-500 focus:outline-none"
            >
              <option value="all">Env: All</option>
              <option value="production">production</option>
              <option value="staging">staging</option>
              <option value="development">development</option>
            </select>
          </div>

          <div className="flex items-center gap-2.5">
            <div className="relative hidden md:block">
              <Search className="h-3.5 w-3.5 text-slate-500 absolute left-2.5 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={globalSearch}
                onChange={(e) => setGlobalSearch(e.target.value)}
                placeholder="Search services, logs, incidents..."
                className="w-56 rounded-md border border-[#222b38] bg-[#0f141c] pl-8 pr-3 py-1.5 text-xs text-slate-200 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none"
              />
            </div>

            {activeProject?.is_demo && (
              <>
                <button
                  type="button"
                  onClick={() => updateOnboarding("in_progress", 1)}
                  data-testid="restart-guided-tour-btn"
                  title="Start or restart interactive Demo Guided Tour"
                  className="inline-flex items-center gap-1.5 rounded-md border border-blue-500/30 bg-blue-500/10 hover:bg-blue-500/20 px-2.5 py-1.5 text-xs font-medium text-blue-300 transition"
                >
                  <HelpCircle className="h-3.5 w-3.5" />
                  <span>Guided Tour</span>
                </button>
                <button
                  type="button"
                  onClick={handleDemoReset}
                  data-testid="reset-demo-btn"
                  title="Reset isolated demo environment"
                  className="inline-flex items-center gap-1.5 rounded-md border border-amber-500/30 bg-amber-500/10 hover:bg-amber-500/20 px-2.5 py-1.5 text-xs font-medium text-amber-300 transition"
                >
                  <RotateCcw className="h-3.5 w-3.5" />
                  <span>Reset Demo</span>
                </button>
              </>
            )}

            <button
              type="button"
              onClick={() => setActiveSection("remediation")}
              title="View pending approvals & alerts"
              className="rounded-md border border-[#222b38] bg-[#0f141c] hover:bg-[#161d28] p-1.5 text-slate-300 transition"
            >
              <Bell className="h-4 w-4" />
            </button>

            <button
              type="button"
              onClick={logout}
              title="Sign out"
              data-testid="logout-btn"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#222b38] bg-[#0f141c] hover:bg-[#161d28] px-2.5 py-1.5 text-xs text-slate-300 transition"
            >
              <LogOut className="h-3.5 w-3.5" />
              <span className="hidden sm:inline">Sign Out</span>
            </button>
          </div>
        </header>

        {/* Page Body */}
        <main className="flex-1 overflow-y-auto p-6">{children}</main>
      </div>

      {activeOrg?.is_demo && onboarding && (
        <DemoOnboarding onboarding={onboarding} onUpdate={updateOnboarding} />
      )}
    </div>
  );
}
