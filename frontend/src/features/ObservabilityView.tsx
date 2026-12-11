"use client";

import React, { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { LoadingState, Panel, StatusBadge } from "@/components/ui/Primitives";

export function ObservabilityView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const [severity, setSeverity] = useState("");
  const [search, setSearch] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["observability", activeOrgId, activeProjectId, severity, search],
    queryFn: () => {
      const params = new URLSearchParams();
      if (severity) params.set("severity", severity);
      if (search) params.set("search", search);
      return apiFetch(
        `/orgs/${activeOrgId}/projects/${activeProjectId}/observability?${params.toString()}`,
        { token }
      );
    },
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  if (isLoading) return <LoadingState message="Loading Observability telemetry..." />;

  const sources = data?.sources || {};
  const logs = data?.logs || [];
  const traces = data?.traces || [];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-semibold text-slate-100">Observability Center</h2>
            {data?.is_demo && <StatusBadge status="demo" label="DEMO DATA" />}
          </div>
          <p className="text-xs text-slate-400">
            Unified log search, metric telemetry, and OpenTelemetry distributed traces.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-[11px]">
          <span className="text-slate-400">Prometheus:</span>
          <StatusBadge
            status={sources.prometheus === "connected" ? "connected" : "warn"}
            label={sources.prometheus === "connected" ? "CONNECTED" : "NOT CONFIGURED"}
          />
          <span className="text-slate-400 ml-2">Loki:</span>
          <StatusBadge
            status={sources.loki === "connected" ? "connected" : "warn"}
            label={sources.loki === "connected" ? "CONNECTED" : "NOT CONFIGURED"}
          />
          <span className="text-slate-400 ml-2">OTel:</span>
          <StatusBadge
            status={sources.opentelemetry === "connected" ? "connected" : "warn"}
            label={sources.opentelemetry === "connected" ? "CONNECTED" : "NOT CONFIGURED"}
          />
        </div>
      </div>

      {/* Logs */}
      <Panel
        title="Log Stream & Error Correlation"
        action={
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Filter log text..."
              className="rounded border border-[#222b38] bg-[#090c10] px-2.5 py-1 text-xs text-slate-200"
            />
            <select
              value={severity}
              onChange={(e) => setSeverity(e.target.value)}
              className="rounded border border-[#222b38] bg-[#090c10] px-2.5 py-1 text-xs text-slate-200"
            >
              <option value="">All Severities</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="ERROR">ERROR</option>
              <option value="WARN">WARN</option>
              <option value="INFO">INFO</option>
            </select>
          </div>
        }
      >
        <div className="space-y-1.5 max-h-80 overflow-y-auto font-mono text-[11px]">
          {logs.map((l: any) => (
            <div
              key={l.id}
              className="rounded border border-[#1a222d] bg-[#090c10] px-3 py-2 flex items-start justify-between gap-3"
            >
              <div className="flex items-start gap-2.5 min-w-0">
                <StatusBadge status={l.severity} />
                <span className="text-blue-400 shrink-0">{l.service_name}</span>
                <span className="text-slate-300 break-all">{l.message}</span>
              </div>
              <span className="text-slate-500 shrink-0">
                {new Date(l.timestamp).toLocaleTimeString()}
              </span>
            </div>
          ))}
          {logs.length === 0 && (
            <p className="text-xs text-slate-500 font-sans">No matching logs found.</p>
          )}
        </div>
      </Panel>

      {/* Traces */}
      <Panel title="Distributed Traces (OpenTelemetry)">
        <div className="space-y-3">
          {traces.map((t: any) => (
            <div
              key={t.id}
              className="rounded-md border border-[#222b38] bg-[#090c10] p-3 space-y-2"
            >
              <div className="flex items-center justify-between text-xs">
                <div className="font-mono text-slate-200">
                  {t.trace_id} · {t.operation_name}
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-amber-300 font-mono">{t.duration_ms} ms</span>
                  <StatusBadge status={t.status_code >= 500 ? "error" : "ok"} label={`HTTP ${t.status_code}`} />
                </div>
              </div>
              <div className="space-y-1">
                {(t.spans || []).map((sp: any, idx: number) => (
                  <div key={idx} className="flex items-center gap-2 text-[11px]">
                    <span className="w-32 text-slate-400 truncate">{sp.service}</span>
                    <div className="flex-1 h-2 bg-[#161d28] rounded overflow-hidden">
                      <div
                        className={`h-full ${sp.duration_ms > 500 ? "bg-red-500" : "bg-blue-500"}`}
                        style={{
                          width: `${Math.min(100, Math.max(4, (sp.duration_ms / (t.duration_ms || 1)) * 100))}%`,
                        }}
                      />
                    </div>
                    <span className="w-16 text-right font-mono text-slate-300">
                      {sp.duration_ms}ms
                    </span>
                  </div>
                ))}
              </div>
            </div>
          ))}
          {traces.length === 0 && (
            <p className="text-xs text-slate-500">No traces ingested yet.</p>
          )}
        </div>
      </Panel>
    </div>
  );
}
