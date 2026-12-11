"use client";

import React, { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, Plus, ShieldAlert, Trash2, XCircle } from "lucide-react";
import { apiFetch, getApiBase } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { EmptyState, LoadingState, Panel, StatusBadge } from "@/components/ui/Primitives";

export function IncidentsView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [severity, setSeverity] = useState("high");

  const { data: incidents = [], isLoading } = useQuery<any[]>({
    queryKey: ["incidents", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/incidents`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function createIncident(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim()) return;
    await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/incidents`, {
      method: "POST",
      token,
      body: JSON.stringify({ title, severity, affected_services: [] }),
    });
    setTitle("");
    queryClient.invalidateQueries({ queryKey: ["incidents"] });
  }

  async function updateStatus(id: string, status: string) {
    await apiFetch(
      `/orgs/${activeOrgId}/projects/${activeProjectId}/incidents/${id}`,
      {
        method: "PATCH",
        token,
        body: JSON.stringify({ status }),
      }
    );
    queryClient.invalidateQueries({ queryKey: ["incidents"] });
  }

  if (isLoading) return <LoadingState message="Loading incidents..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Incident Intelligence</h2>
        <p className="text-xs text-slate-400">
          Full lifecycle incident tracking (OPEN → INVESTIGATING → IDENTIFIED → REMEDIATION_PENDING → RESOLVED → CLOSED).
        </p>
      </div>

      <Panel title="Create Incident">
        <form onSubmit={createIncident} className="flex flex-wrap gap-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Incident title..."
            className="flex-1 min-w-[220px] rounded border border-[#222b38] bg-[#090c10] px-3 py-1.5 text-xs text-slate-100"
          />
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded border border-[#222b38] bg-[#090c10] px-2.5 py-1.5 text-xs text-slate-200"
          >
            <option value="critical">critical</option>
            <option value="high">high</option>
            <option value="medium">medium</option>
            <option value="low">low</option>
          </select>
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
          >
            <Plus className="h-3.5 w-3.5" />
            <span>Create</span>
          </button>
        </form>
      </Panel>

      <div className="space-y-3">
        {incidents.map((inc) => (
          <Panel
            key={inc.id}
            title={inc.title}
            subtitle={`Detected: ${new Date(inc.detected_at).toLocaleString()} · Affected: ${(inc.affected_services_json || []).join(", ") || "N/A"}`}
            action={
              <div className="flex items-center gap-2">
                <StatusBadge status={inc.severity} />
                <select
                  value={inc.status}
                  onChange={(e) => updateStatus(inc.id, e.target.value)}
                  className="rounded border border-[#222b38] bg-[#090c10] px-2 py-1 text-[11px] text-slate-200"
                >
                  {["OPEN", "INVESTIGATING", "IDENTIFIED", "REMEDIATION_PENDING", "RESOLVED", "CLOSED"].map((st) => (
                    <option key={st} value={st}>{st}</option>
                  ))}
                </select>
              </div>
            }
          >
            <p className="text-xs text-slate-300">{inc.description || "No description provided."}</p>
            {inc.root_cause && (
              <p className="mt-2 text-xs text-emerald-300">Root Cause: {inc.root_cause}</p>
            )}
          </Panel>
        ))}
        {incidents.length === 0 && (
          <EmptyState title="No Incidents" description="No incidents recorded for this project." />
        )}
      </div>
    </div>
  );
}

export function DeploymentsView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const [impact, setImpact] = useState<any | null>(null);

  const { data: deployments = [], isLoading } = useQuery<any[]>({
    queryKey: ["deployments", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/deployments`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function inspectImpact(id: string) {
    const res = await apiFetch(
      `/orgs/${activeOrgId}/projects/${activeProjectId}/deployments/${id}/impact`,
      { token }
    );
    setImpact(res);
  }

  if (isLoading) return <LoadingState message="Loading deployments..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Deployment & Change Impact Intelligence</h2>
        <p className="text-xs text-slate-400">
          Release tracking, config diffs, risk scoring, and pre-deployment impact analysis.
        </p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <Panel title="Deployment History" className="lg:col-span-2">
          <div className="space-y-2">
            {deployments.map((d) => (
              <div
                key={d.id}
                className="rounded border border-[#222b38] bg-[#090c10] p-3 flex items-center justify-between gap-3"
              >
                <div className="min-w-0">
                  <div className="flex items-center gap-2 text-xs font-semibold text-slate-100">
                    <span>{d.service_name}</span>
                    <span className="font-mono text-blue-400">{d.version}</span>
                    <span className="font-mono text-slate-500">{d.commit_sha}</span>
                  </div>
                  <p className="text-xs text-slate-400 mt-0.5 truncate">{d.commit_message}</p>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <StatusBadge status={d.status} />
                  <button
                    type="button"
                    onClick={() => inspectImpact(d.id)}
                    className="rounded border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-2.5 py-1 text-[11px] text-slate-200"
                  >
                    Impact Analysis
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Change Impact Analysis">
          {impact ? (
            <div className="space-y-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="font-semibold text-slate-100">
                  {impact.service_name} {impact.version}
                </span>
                <StatusBadge
                  status={impact.risk_level === "HIGH" ? "critical" : "medium"}
                  label={`RISK ${impact.risk_score}/100`}
                />
              </div>
              <div>
                <div className="text-[10px] uppercase text-slate-500 font-semibold">Impacted Services</div>
                <div className="mt-1 flex flex-wrap gap-1">
                  {(impact.impacted_services || []).map((s: string) => (
                    <span key={s} className="rounded bg-[#090c10] border border-[#222b38] px-2 py-0.5 text-[11px]">
                      {s}
                    </span>
                  ))}
                </div>
              </div>
              <div>
                <div className="text-[10px] uppercase text-slate-500 font-semibold">Config Diff</div>
                <pre className="mt-1 rounded bg-[#090c10] border border-[#222b38] p-2 text-[10px] text-slate-300 overflow-auto">
                  {JSON.stringify(impact.config_diff, null, 2)}
                </pre>
              </div>
              <div>
                <div className="text-[10px] uppercase text-slate-500 font-semibold">Rollback Proposal</div>
                <p className="mt-1 text-amber-300">{impact.rollback_plan}</p>
              </div>
            </div>
          ) : (
            <p className="text-xs text-slate-400">
              Select a deployment to analyze impacted dependencies, config diffs, and rollback readiness.
            </p>
          )}
        </Panel>
      </div>
    </div>
  );
}

export function SecurityView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const [scanResult, setScanResult] = useState<any | null>(null);
  const [scanning, setScanning] = useState(false);

  const { data: findings = [], isLoading } = useQuery<any[]>({
    queryKey: ["security", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/security`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function runOsvScan() {
    setScanning(true);
    try {
      const res = await apiFetch(
        `/orgs/${activeOrgId}/projects/${activeProjectId}/security/scan`,
        { method: "POST", token }
      );
      setScanResult(res);
    } finally {
      setScanning(false);
    }
  }

  if (isLoading) return <LoadingState message="Loading security findings..." />;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">Security Center</h2>
          <p className="text-xs text-slate-400">
            OSV dependency vulnerability scanning, secret redaction checks, and container posture.
          </p>
        </div>
        <button
          type="button"
          onClick={runOsvScan}
          disabled={scanning}
          className="rounded-md bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
        >
          {scanning ? "Scanning OSV API..." : "Run Live OSV Scan"}
        </button>
      </div>

      {scanResult && (
        <Panel title="Live OSV API Scan Output" subtitle={`Source: ${scanResult.source || "osv"}`}>
          <pre className="text-[11px] font-mono text-slate-300 overflow-auto max-h-48">
            {JSON.stringify(scanResult, null, 2)}
          </pre>
        </Panel>
      )}

      <div className="space-y-3">
        {findings.map((f) => (
          <Panel
            key={f.id}
            title={f.title}
            subtitle={`${f.category} · Package: ${f.package_name} (${f.current_version} → ${f.fixed_version})`}
            action={<StatusBadge status={f.severity} />}
          >
            <p className="text-xs text-slate-300">{f.description}</p>
            <div className="mt-2 rounded bg-[#090c10] border border-[#222b38] px-3 py-1.5 font-mono text-[11px] text-amber-300">
              Evidence (Redacted): {f.redacted_evidence}
            </div>
            <p className="mt-2 text-xs text-emerald-300">Remediation: {f.remediation}</p>
          </Panel>
        ))}
      </div>
    </div>
  );
}

export function SREView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();

  const { data: sre, isLoading } = useQuery({
    queryKey: ["sre", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/sre`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  const { data: anomalies } = useQuery({
    queryKey: ["anomalies", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/anomalies`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  if (isLoading) return <LoadingState message="Loading SRE & Predictive Intelligence..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">SRE & Predictive Intelligence</h2>
        <p className="text-xs text-slate-400">
          SLIs, SLOs, error budgets, MTTR/MTTD, and statistical baseline anomaly detection.
        </p>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-3.5">
          <div className="text-[11px] text-slate-400">Tracked SLOs</div>
          <div className="text-xl font-semibold text-slate-100 mt-1">{sre?.slos?.length ?? 0}</div>
        </div>
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-3.5">
          <div className="text-[11px] text-slate-400">Incident Frequency</div>
          <div className="text-xl font-semibold text-slate-100 mt-1">{sre?.incident_frequency ?? 0}</div>
        </div>
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-3.5">
          <div className="text-[11px] text-slate-400">MTTD</div>
          <div className="text-xl font-semibold text-slate-100 mt-1">{sre?.mttd_minutes != null ? `${sre.mttd_minutes}m` : "N/A"}</div>
        </div>
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-3.5">
          <div className="text-[11px] text-slate-400">MTTR</div>
          <div className="text-xl font-semibold text-slate-100 mt-1">{sre?.mttr_minutes != null ? `${sre.mttr_minutes}m` : "N/A"}</div>
        </div>
      </div>

      <Panel title="Predictive Statistical Anomaly Detection">
        <div className="space-y-2">
          {(anomalies?.anomalies || []).map((a: any, idx: number) => (
            <div
              key={idx}
              className="rounded border border-[#222b38] bg-[#090c10] p-3 flex items-center justify-between gap-2 text-xs"
            >
              <div>
                <span className="font-semibold text-slate-100">{a.service_name}</span>
                <span className="text-slate-400"> · {a.metric_name}: </span>
                <span className="font-mono text-amber-300">
                  {a.current_value}{a.unit} (baseline {a.baseline_mean}{a.unit}, z={a.z_score})
                </span>
              </div>
              <StatusBadge status={a.classification} />
            </div>
          ))}
          {(!anomalies?.anomalies || anomalies.anomalies.length === 0) && (
            <p className="text-xs text-slate-400">No statistical anomalies detected in current baseline.</p>
          )}
        </div>
      </Panel>
    </div>
  );
}

export function RemediationView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const queryClient = useQueryClient();

  const { data: approvals = [], isLoading } = useQuery<any[]>({
    queryKey: ["approvals", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/approvals`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function decide(id: string, decision: "approve" | "reject") {
    await apiFetch(
      `/orgs/${activeOrgId}/projects/${activeProjectId}/approvals/${id}/decision`,
      {
        method: "POST",
        token,
        body: JSON.stringify({ decision, comment: "Processed from Remediation Center" }),
      }
    );
    queryClient.invalidateQueries();
  }

  if (isLoading) return <LoadingState message="Loading remediation queue..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Autonomous Remediation & Approvals</h2>
        <p className="text-xs text-slate-400">
          All consequential actions require explicit human approval, audit logging, and post-action verification.
        </p>
      </div>

      <div className="space-y-3">
        {approvals.map((req) => (
          <Panel
            key={req.id}
            title={req.title}
            subtitle={`Action: ${req.action_type} · Requested by ${req.requested_by}`}
            action={<StatusBadge status={req.status} />}
          >
            <p className="text-xs text-slate-300">{req.description}</p>
            <p className="mt-1 text-xs text-amber-300">Impact: {req.impact_summary}</p>
            {req.status === "pending" && (
              <div className="mt-3 flex gap-2">
                <button
                  type="button"
                  onClick={() => decide(req.id, "approve")}
                  className="inline-flex items-center gap-1.5 rounded bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-xs font-medium text-white"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Approve & Execute</span>
                </button>
                <button
                  type="button"
                  onClick={() => decide(req.id, "reject")}
                  className="inline-flex items-center gap-1.5 rounded border border-red-500/40 bg-red-500/10 hover:bg-red-500/20 px-3 py-1.5 text-xs text-red-300"
                >
                  <XCircle className="h-3.5 w-3.5" />
                  <span>Reject</span>
                </button>
              </div>
            )}
            {req.execution_result_json?.verification && (
              <div className="mt-3 rounded border border-emerald-500/30 bg-emerald-500/10 p-2.5 text-xs text-emerald-300">
                Verification: {(req.execution_result_json.verification || []).join(" ")}
              </div>
            )}
          </Panel>
        ))}
        {approvals.length === 0 && (
          <EmptyState
            title="No Remediation Requests"
            description="Run an investigation in AI Agent Workspace to generate approval-gated remediation proposals."
          />
        )}
      </div>
    </div>
  );
}

export function AnalyticsView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();

  const { data, isLoading } = useQuery({
    queryKey: ["analytics", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/analytics`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function downloadReport(fmt: "csv" | "pdf") {
    const res = await fetch(
      `${getApiBase()}/orgs/${activeOrgId}/projects/${activeProjectId}/analytics/export?format=${fmt}`,
      { headers: { Authorization: `Bearer ${token}` } }
    );
    const blob = await res.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `ai-ops-analytics.${fmt}`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (isLoading) return <LoadingState message="Loading analytics..." />;

  return (
    <div className="space-y-5">
      <div className="flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">Analytics & Reporting</h2>
          <p className="text-xs text-slate-400">Operational metrics and downloadable compliance exports.</p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={() => downloadReport("csv")}
            className="inline-flex items-center gap-1.5 rounded border border-[#222b38] bg-[#0f141c] hover:bg-[#161d28] px-3 py-1.5 text-xs text-slate-200"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export CSV</span>
          </button>
          <button
            type="button"
            onClick={() => downloadReport("pdf")}
            className="inline-flex items-center gap-1.5 rounded border border-[#222b38] bg-[#0f141c] hover:bg-[#161d28] px-3 py-1.5 text-xs text-slate-200"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Export PDF</span>
          </button>
        </div>
      </div>

      <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-4">
          <div className="text-xs text-slate-400">Deployment Success Rate</div>
          <div className="text-2xl font-semibold text-slate-100 mt-1">
            {data?.deployment_success_rate_pct != null ? `${data.deployment_success_rate_pct}%` : "N/A"}
          </div>
        </div>
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-4">
          <div className="text-xs text-slate-400">Agent Completion Rate</div>
          <div className="text-2xl font-semibold text-slate-100 mt-1">
            {data?.agent_completion_rate_pct != null ? `${data.agent_completion_rate_pct}%` : "N/A"}
          </div>
        </div>
        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-4">
          <div className="text-xs text-slate-400">Remediation Success Rate</div>
          <div className="text-2xl font-semibold text-slate-100 mt-1">
            {data?.remediation_success_rate_pct != null ? `${data.remediation_success_rate_pct}%` : "N/A"}
          </div>
        </div>
      </div>
    </div>
  );
}

export function MemoryView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const queryClient = useQueryClient();
  const [title, setTitle] = useState("");
  const [content, setContent] = useState("");

  const { data: memories = [], isLoading } = useQuery<any[]>({
    queryKey: ["memory", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/memory`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function addMemory(e: React.FormEvent) {
    e.preventDefault();
    if (!title.trim() || !content.trim()) return;
    await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/memory`, {
      method: "POST",
      token,
      body: JSON.stringify({ title, content, memory_type: "architecture", tags: ["manual"] }),
    });
    setTitle("");
    setContent("");
    queryClient.invalidateQueries({ queryKey: ["memory"] });
  }

  async function removeMemory(id: string) {
    await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/memory/${id}`, {
      method: "DELETE",
      token,
    });
    queryClient.invalidateQueries({ queryKey: ["memory"] });
  }

  if (isLoading) return <LoadingState message="Loading operational memory..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Operational Memory</h2>
        <p className="text-xs text-slate-400">
          Organization-isolated, inspectable, and deletable operational knowledge.
        </p>
      </div>

      <Panel title="Add Operational Memory">
        <form onSubmit={addMemory} className="space-y-2">
          <input
            type="text"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="Pattern or architecture title..."
            className="w-full rounded border border-[#222b38] bg-[#090c10] px-3 py-1.5 text-xs text-slate-100"
          />
          <textarea
            value={content}
            onChange={(e) => setContent(e.target.value)}
            placeholder="Describe service relationships, past incident patterns, or runbook notes..."
            rows={2}
            className="w-full rounded border border-[#222b38] bg-[#090c10] px-3 py-1.5 text-xs text-slate-100"
          />
          <button
            type="submit"
            className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
          >
            Save Memory
          </button>
        </form>
      </Panel>

      <div className="space-y-2.5">
        {memories.map((m) => (
          <Panel
            key={m.id}
            title={m.title}
            subtitle={m.memory_type}
            action={
              <button
                type="button"
                onClick={() => removeMemory(m.id)}
                className="text-slate-400 hover:text-red-400"
                title="Delete memory"
              >
                <Trash2 className="h-4 w-4" />
              </button>
            }
          >
            <p className="text-xs text-slate-300">{m.content}</p>
          </Panel>
        ))}
      </div>
    </div>
  );
}

export function IntegrationsView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const queryClient = useQueryClient();
  const [inputs, setInputs] = useState<Record<string, string>>({});

  const { data: integrations = [], isLoading } = useQuery<any[]>({
    queryKey: ["integrations", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/integrations`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  async function connectProvider(provider: string) {
    const val = inputs[provider] || "";
    const config =
      provider === "github"
        ? { repo: val }
        : provider === "prometheus" || provider === "loki"
        ? { url: val }
        : {};
    await apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/integrations/connect`, {
      method: "POST",
      token,
      body: JSON.stringify({ provider, config, permissions: ["read"] }),
    });
    queryClient.invalidateQueries({ queryKey: ["integrations"] });
  }

  if (isLoading) return <LoadingState message="Loading integrations..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Integrations Center</h2>
        <p className="text-xs text-slate-400">
          Modular adapters with live connection testing, permission visibility, and honest status reporting.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {integrations.map((int) => (
          <Panel
            key={int.id}
            title={int.display_name}
            subtitle={`Permissions: ${(int.permissions_json || []).join(", ")}`}
            action={<StatusBadge status={int.status} />}
          >
            <div className="space-y-2.5 text-xs">
              {int.error_detail && (
                <p className="text-red-400 text-[11px]">{int.error_detail}</p>
              )}
              {(int.provider === "github" || int.provider === "prometheus" || int.provider === "loki") && (
                <div className="flex gap-2">
                  <input
                    type="text"
                    value={inputs[int.provider] || ""}
                    onChange={(e) =>
                      setInputs((prev) => ({ ...prev, [int.provider]: e.target.value }))
                    }
                    placeholder={
                      int.provider === "github"
                        ? "owner/repo (e.g. tiangolo/fastapi)"
                        : "https://prometheus.example.com"
                    }
                    className="flex-1 rounded border border-[#222b38] bg-[#090c10] px-2.5 py-1.5 text-xs text-slate-100"
                  />
                  <button
                    type="button"
                    onClick={() => connectProvider(int.provider)}
                    className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
                  >
                    Connect & Test
                  </button>
                </div>
              )}
              {(int.provider === "osv" || int.provider === "docker" || int.provider === "opentelemetry") && (
                <button
                  type="button"
                  onClick={() => connectProvider(int.provider)}
                  className="rounded border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-3 py-1.5 text-xs text-slate-200"
                >
                  Test Connection
                </button>
              )}
            </div>
          </Panel>
        ))}
      </div>
    </div>
  );
}

export function AuditView() {
  const { token, activeOrgId } = useAppStore();

  const { data: logs = [], isLoading } = useQuery<any[]>({
    queryKey: ["audit-logs", activeOrgId],
    queryFn: () => apiFetch(`/orgs/${activeOrgId}/audit-logs`, { token }),
    enabled: !!token && !!activeOrgId,
  });

  if (isLoading) return <LoadingState message="Loading audit trail..." />;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Audit Center</h2>
        <p className="text-xs text-slate-400">
          Immutable log of user actions, agent investigations, approvals, and integration events.
        </p>
      </div>

      <Panel>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#222b38] text-slate-400">
              <tr>
                <th className="py-2 pr-4">Timestamp</th>
                <th className="py-2 pr-4">Actor</th>
                <th className="py-2 pr-4">Action</th>
                <th className="py-2 pr-4">Resource</th>
                <th className="py-2 pr-4">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1a222d]">
              {logs.map((l) => (
                <tr key={l.id}>
                  <td className="py-2 pr-4 text-slate-400 whitespace-nowrap">
                    {new Date(l.created_at).toLocaleString()}
                  </td>
                  <td className="py-2 pr-4 text-slate-200">{l.actor_email}</td>
                  <td className="py-2 pr-4 font-mono text-blue-400">{l.action}</td>
                  <td className="py-2 pr-4 text-slate-400">{l.resource_type}</td>
                  <td className="py-2 pr-4"><StatusBadge status={l.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}

export function SettingsView() {
  const { token, activeOrgId, setOrganizations, setProjects } = useAppStore();
  const [orgName, setOrgName] = useState("");
  const [projectName, setProjectName] = useState("");
  const [env, setEnv] = useState("production");
  const [msg, setMsg] = useState<string | null>(null);

  async function createOrg(e: React.FormEvent) {
    e.preventDefault();
    if (!orgName.trim()) return;
    await apiFetch("/orgs", {
      method: "POST",
      token,
      body: JSON.stringify({ name: orgName }),
    });
    const orgs = await apiFetch("/orgs", { token });
    setOrganizations(orgs);
    setOrgName("");
    setMsg("Organization created.");
  }

  async function createProject(e: React.FormEvent) {
    e.preventDefault();
    if (!projectName.trim() || !activeOrgId) return;
    await apiFetch(`/orgs/${activeOrgId}/projects`, {
      method: "POST",
      token,
      body: JSON.stringify({ name: projectName, environment: env }),
    });
    const projs = await apiFetch(`/orgs/${activeOrgId}/projects`, { token });
    setProjects(projs);
    setProjectName("");
    setMsg("Project created.");
  }

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-lg font-semibold text-slate-100">Workspace Settings</h2>
        <p className="text-xs text-slate-400">Manage organizations, projects, and tenant isolation.</p>
      </div>

      {msg && (
        <div className="rounded border border-emerald-500/30 bg-emerald-500/10 px-3 py-2 text-xs text-emerald-300">
          {msg}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Panel title="Create Organization">
          <form onSubmit={createOrg} className="flex gap-2">
            <input
              type="text"
              value={orgName}
              onChange={(e) => setOrgName(e.target.value)}
              placeholder="New organization name..."
              className="flex-1 rounded border border-[#222b38] bg-[#090c10] px-3 py-1.5 text-xs text-slate-100"
            />
            <button
              type="submit"
              className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
            >
              Create
            </button>
          </form>
        </Panel>

        <Panel title="Create Project in Active Organization">
          <form onSubmit={createProject} className="flex gap-2">
            <input
              type="text"
              value={projectName}
              onChange={(e) => setProjectName(e.target.value)}
              placeholder="New project name..."
              className="flex-1 rounded border border-[#222b38] bg-[#090c10] px-3 py-1.5 text-xs text-slate-100"
            />
            <select
              value={env}
              onChange={(e) => setEnv(e.target.value)}
              className="rounded border border-[#222b38] bg-[#090c10] px-2 py-1.5 text-xs text-slate-200"
            >
              <option value="production">production</option>
              <option value="staging">staging</option>
              <option value="development">development</option>
            </select>
            <button
              type="submit"
              className="rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-xs font-medium text-white"
            >
              Create
            </button>
          </form>
        </Panel>
      </div>
    </div>
  );
}
