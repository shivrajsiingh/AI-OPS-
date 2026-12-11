"use client";

import React, { useState } from "react";
import ReactECharts from "echarts-for-react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, Flame, FolderPlus, Play, Plug, RefreshCw } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { LoadingState, ErrorState, Panel, StatusBadge } from "@/components/ui/Primitives";

const CHAOS_SCENARIOS = [
  { id: "high_latency", label: "High Latency" },
  { id: "failed_deployment", label: "Failed Deployment" },
  { id: "db_connection_failure", label: "DB Connection Failure" },
  { id: "dependency_vulnerability", label: "Dependency CVE" },
  { id: "service_unavailable", label: "Service Down (OOM)" },
  { id: "resource_pressure", label: "Resource Pressure" },
  { id: "none", label: "Healthy Baseline" },
];

export function CommandCenterView() {
  const { token, organizations, activeOrgId, projects, activeProjectId, setActiveSection } = useAppStore();
  const queryClient = useQueryClient();
  const [chaosLoading, setChaosLoading] = useState<string | null>(null);

  const activeOrg = organizations.find((o) => o.id === activeOrgId);

  const { data, isLoading, error, refetch } = useQuery({
    queryKey: ["overview", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/overview`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
    refetchInterval: 15000,
  });

  if (!activeOrgId) {
    return <LoadingState message="Select an organization..." />;
  }

  if (!activeProjectId || (data && data.overall_status === "NO_TELEMETRY" && !data.project?.is_demo)) {
    return (
      <div className="space-y-5" data-testid="empty-workspace-onboarding">
        <div className="flex items-center justify-between">
          <div>
            <div className="flex items-center gap-2.5">
              <h2 className="text-lg font-semibold text-slate-100">Command Center</h2>
              <StatusBadge status="warn" label="NO TELEMETRY" />
            </div>
            <p className="text-xs text-slate-400 mt-0.5">
              Organization: {activeOrg?.name} {activeProjectId ? `· Project: ${projects.find((p) => p.id === activeProjectId)?.name}` : "· 0 projects"}
            </p>
          </div>
        </div>

        <Panel
          title="No infrastructure connected yet."
          subtitle="This personal workspace starts clean with zero sample services, incidents, or synthetic telemetry."
        >
          <div className="space-y-4 text-xs text-slate-300">
            <p>
              Connect your infrastructure or ingest OpenTelemetry data to activate live monitoring, topology discovery, and autonomous incident investigation.
            </p>
            <div className="flex flex-wrap gap-2.5">
              <button
                type="button"
                data-testid="onboarding-create-project-btn"
                onClick={() => setActiveSection("settings")}
                className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 hover:bg-blue-500 px-3.5 py-2 text-xs font-medium text-white"
              >
                <FolderPlus className="h-3.5 w-3.5" />
                <span>Create Project</span>
              </button>
              <button
                type="button"
                data-testid="onboarding-connect-integration-btn"
                onClick={() => setActiveSection("integrations")}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-3.5 py-2 text-xs font-medium text-slate-200"
              >
                <Plug className="h-3.5 w-3.5" />
                <span>Connect Integration</span>
              </button>
              <button
                type="button"
                data-testid="onboarding-ingest-telemetry-btn"
                onClick={() => setActiveSection("observability")}
                className="inline-flex items-center gap-1.5 rounded-md border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-3.5 py-2 text-xs font-medium text-slate-200"
              >
                <Activity className="h-3.5 w-3.5" />
                <span>Ingest Telemetry (OTel)</span>
              </button>
            </div>
          </div>
        </Panel>
      </div>
    );
  }

  if (isLoading) return <LoadingState message="Loading Command Center..." />;
  if (error) return <ErrorState message={(error as Error).message} />;

  const kpis = data?.kpis || {};
  const latencyPoints = data?.charts?.latency_p95 || [];
  const cpuPoints = data?.charts?.cpu_utilization || [];

  const chartOption = {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    legend: {
      data: ["Checkout Latency p95 (ms)", "Checkout CPU (%)"],
      textStyle: { color: "#94a3b8", fontSize: 11 },
    },
    grid: { left: 45, right: 45, top: 36, bottom: 26 },
    xAxis: {
      type: "category",
      data: latencyPoints
        .filter((p: any) => p.service === "checkout-service")
        .map((p: any) => new Date(p.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })),
      axisLabel: { color: "#64748b", fontSize: 10 },
      axisLine: { lineStyle: { color: "#222b38" } },
    },
    yAxis: [
      {
        type: "value",
        name: "ms",
        nameTextStyle: { color: "#64748b", fontSize: 10 },
        axisLabel: { color: "#64748b", fontSize: 10 },
        splitLine: { lineStyle: { color: "#1a222d" } },
      },
      {
        type: "value",
        name: "%",
        max: 100,
        nameTextStyle: { color: "#64748b", fontSize: 10 },
        axisLabel: { color: "#64748b", fontSize: 10 },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: "Checkout Latency p95 (ms)",
        type: "line",
        smooth: true,
        data: latencyPoints
          .filter((p: any) => p.service === "checkout-service")
          .map((p: any) => p.value),
        itemStyle: { color: "#3b82f6" },
        areaStyle: { color: "rgba(59,130,246,0.12)" },
      },
      {
        name: "Checkout CPU (%)",
        type: "line",
        yAxisIndex: 1,
        smooth: true,
        data: cpuPoints
          .filter((p: any) => p.service === "checkout-service")
          .map((p: any) => p.value),
        itemStyle: { color: "#f59e0b" },
      },
    ],
  };

  async function triggerChaos(scenario: string) {
    setChaosLoading(scenario);
    try {
      await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/demo/chaos`, {
        method: "POST",
        token,
        body: JSON.stringify({ scenario }),
      });
      await queryClient.invalidateQueries();
    } finally {
      setChaosLoading(null);
    }
  }

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2.5">
            <h2 className="text-lg font-semibold text-slate-100">
              Command Center
            </h2>
            <StatusBadge status={data.overall_status} />
            <StatusBadge
              status={data.project?.is_demo ? "demo" : "ok"}
              label={data.data_label}
            />
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Project: {data.project?.name} ({data.project?.environment})
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => refetch()}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#222b38] bg-[#0f141c] hover:bg-[#161d28] px-3 py-1.5 text-xs text-slate-300"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            <span>Refresh</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveSection("agent-workspace")}
            className="inline-flex items-center gap-1.5 rounded-md bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
          >
            <Play className="h-3.5 w-3.5" />
            <span>Investigate with AI OPS</span>
          </button>
        </div>
      </div>

      {/* Isolated Chaos Simulator (Demo Mode Only) */}
      {data.project?.is_demo && (
        <Panel
          title="Isolated Chaos & Failure Simulator"
          subtitle={`Active Scenario: ${data.active_chaos_scenario} — Operates exclusively on isolated DEMO DATA`}
          action={<Flame className="h-4 w-4 text-amber-400" />}
        >
          <div className="flex flex-wrap gap-2">
            {CHAOS_SCENARIOS.map((sc) => {
              const active = data.active_chaos_scenario === sc.id;
              return (
                <button
                  key={sc.id}
                  type="button"
                  disabled={chaosLoading !== null}
                  onClick={() => triggerChaos(sc.id)}
                  className={`rounded-md border px-3 py-1.5 text-xs font-medium transition ${
                    active
                      ? "border-amber-500/50 bg-amber-500/15 text-amber-300"
                      : "border-[#222b38] bg-[#090c10] text-slate-300 hover:border-slate-600"
                  }`}
                >
                  {chaosLoading === sc.id ? "Applying..." : sc.label}
                </button>
              );
            })}
          </div>
        </Panel>
      )}

      {/* KPI Grid */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        {[
          { label: "Active Incidents", value: kpis.active_incidents ?? 0, sub: `${kpis.critical_alerts ?? 0} critical` },
          { label: "Service Availability", value: kpis.service_availability_pct != null ? `${kpis.service_availability_pct}%` : "N/A", sub: `${kpis.total_resources ?? 0} resources` },
          { label: "Request Latency (Avg)", value: kpis.request_latency_ms != null ? `${kpis.request_latency_ms} ms` : "N/A", sub: "across services" },
          { label: "Error Rate (Avg)", value: kpis.error_rate_pct != null ? `${kpis.error_rate_pct}%` : "N/A", sub: "5xx & timeouts" },
          { label: "CPU Utilization", value: kpis.cpu_utilization_pct != null ? `${kpis.cpu_utilization_pct}%` : "N/A", sub: "cluster average" },
          { label: "Memory Utilization", value: kpis.memory_utilization_pct != null ? `${kpis.memory_utilization_pct}%` : "N/A", sub: "cluster average" },
          { label: "Open Security Findings", value: kpis.open_security_findings ?? 0, sub: "OSV & config checks" },
          { label: "SLO Targets", value: data.slo_summary?.length ?? 0, sub: "tracked SLIs" },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-lg border border-[#222b38] bg-[#0f141c] p-3.5"
          >
            <div className="text-[11px] font-medium text-slate-400">{item.label}</div>
            <div className="mt-1 text-xl font-semibold text-slate-100">{item.value}</div>
            <div className="mt-0.5 text-[11px] text-slate-500">{item.sub}</div>
          </div>
        ))}
      </div>

      {/* Charts + Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel
          className="lg:col-span-2"
          title="Service Latency & CPU Telemetry"
          subtitle="Real-time ingested / demo baseline metrics"
        >
          {latencyPoints.length > 0 ? (
            <ReactECharts option={chartOption} style={{ height: 260 }} />
          ) : (
            <div className="py-16 text-center text-xs text-slate-500">
              No metric telemetry ingested for this project yet.
            </div>
          )}
        </Panel>

        <Panel title="SLO Compliance" subtitle="Error budget remaining">
          <div className="space-y-3">
            {(data.slo_summary || []).map((slo: any) => (
              <div key={slo.id} className="space-y-1">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-medium text-slate-200">{slo.service_name}</span>
                  <span className="text-slate-400">
                    {slo.current_pct}% / {slo.target_pct}%
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-[#161d28] overflow-hidden">
                  <div
                    className={`h-full rounded-full ${
                      slo.error_budget_remaining_pct < 25
                        ? "bg-red-500"
                        : slo.error_budget_remaining_pct < 60
                        ? "bg-amber-500"
                        : "bg-emerald-500"
                    }`}
                    style={{ width: `${Math.min(100, Math.max(4, slo.error_budget_remaining_pct))}%` }}
                  />
                </div>
              </div>
            ))}
            {(!data.slo_summary || data.slo_summary.length === 0) && (
              <p className="text-xs text-slate-500">No SLO targets configured.</p>
            )}
          </div>
        </Panel>
      </div>

      {/* Incidents & Deployments */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <Panel title="Recent Incidents">
          <div className="space-y-2">
            {(data.recent_incidents || []).map((inc: any) => (
              <div
                key={inc.id}
                onClick={() => setActiveSection("incidents")}
                className="cursor-pointer rounded-md border border-[#222b38] bg-[#090c10] hover:border-slate-600 p-3 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="text-xs font-medium text-slate-200 truncate">{inc.title}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {(inc.affected_services_json || []).join(", ")}
                  </div>
                </div>
                <div className="flex items-center gap-1.5 shrink-0">
                  <StatusBadge status={inc.severity} />
                  <StatusBadge status={inc.status} />
                </div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Recent Agent Investigations">
          <div className="space-y-2">
            {(data.recent_investigations || []).map((t: any) => (
              <div
                key={t.id}
                onClick={() => setActiveSection("agent-workspace")}
                className="cursor-pointer rounded-md border border-[#222b38] bg-[#090c10] hover:border-slate-600 p-3 flex items-center justify-between gap-2"
              >
                <div className="min-w-0">
                  <div className="text-xs font-medium text-slate-200 truncate">{t.prompt}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    Confidence: {Math.round((t.confidence_score || 0) * 100)}%
                  </div>
                </div>
                <StatusBadge status={t.status} />
              </div>
            ))}
            {(!data.recent_investigations || data.recent_investigations.length === 0) && (
              <p className="text-xs text-slate-500">No investigations run yet. Open AI Agent Workspace to start one.</p>
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
