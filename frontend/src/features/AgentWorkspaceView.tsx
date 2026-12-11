"use client";

import React, { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Bot, CheckCircle2, Loader2, Play, ShieldAlert, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import type { AgentTask } from "@/types";
import { Panel, StatusBadge } from "@/components/ui/Primitives";

const DEMO_PROMPTS = [
  "Investigate why checkout-service is experiencing high latency.",
  "Investigate the recent failed deployment and configuration diff.",
  "Check for database connection pool exhaustion on postgres-primary.",
  "Scan project dependencies for critical security vulnerabilities via OSV.",
  "Evaluate service availability and SLO error budget burn.",
];

export function AgentWorkspaceView() {
  const { token, activeOrgId, projects, activeProjectId, setActiveSection } = useAppStore();
  const activeProject = projects.find((p) => p.id === activeProjectId);
  const isDemoProject = !!activeProject?.is_demo;

  const queryClient = useQueryClient();
  const [prompt, setPrompt] = useState("");
  const [running, setRunning] = useState(false);
  const [selectedTask, setSelectedTask] = useState<AgentTask | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setSelectedTask(null);
    setError(null);
    setPrompt(isDemoProject ? DEMO_PROMPTS[0] : "");
  }, [activeOrgId, activeProjectId, isDemoProject]);

  const { data: aiStatus } = useQuery<{
    configured_provider: string;
    active_provider: string;
    fallback_provider: string;
    model: string;
    gemini_model: string;
    api_key_configured: boolean;
    status: string;
  }>({
    queryKey: ["ai-status"],
    queryFn: () => apiFetch("/agents/ai-status", { token }),
    enabled: !!token,
  });

  const { data: readiness } = useQuery<{
    ready: boolean;
    is_demo: boolean;
    missing_evidence: string[];
    unavailable_integrations: string[];
  }>({
    queryKey: ["agent-readiness", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/agents/readiness`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  const canInvestigate = isDemoProject || (!!activeProjectId && !!readiness?.ready);

  const { data: history = [] } = useQuery<AgentTask[]>({
    queryKey: ["agent-tasks", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/agents/tasks`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  const { data: approvals = [] } = useQuery<any[]>({
    queryKey: ["approvals", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/approvals`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  const activeTask = selectedTask || history[0] || null;
  const pendingApproval = approvals.find(
    (a) => a.task_id === activeTask?.id && a.status === "pending"
  );

  async function runInvestigation(e: React.FormEvent) {
    e.preventDefault();
    if (!prompt.trim() || !activeOrgId || !activeProjectId) return;
    setRunning(true);
    setError(null);
    try {
      const task = await apiFetch<AgentTask>(
        `/orgs/${activeOrgId}/projects/${activeProjectId}/agents/investigate`,
        {
          method: "POST",
          token,
          body: JSON.stringify({ prompt }),
        }
      );
      setSelectedTask(task);
      await queryClient.invalidateQueries({ queryKey: ["agent-tasks"] });
      await queryClient.invalidateQueries({ queryKey: ["approvals"] });
      await queryClient.invalidateQueries({ queryKey: ["overview"] });
    } catch (err: any) {
      setError(err.message || "Investigation failed");
    } finally {
      setRunning(false);
    }
  }

  async function handleApprovalDecision(approvalId: string, decision: "approve" | "reject") {
    await apiFetch(
      `/orgs/${activeOrgId}/projects/${activeProjectId}/approvals/${approvalId}/decision`,
      {
        method: "POST",
        token,
        body: JSON.stringify({ decision, comment: "Reviewed in AI Agent Workspace" }),
      }
    );
    await queryClient.invalidateQueries();
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <h2 className="text-lg font-semibold text-slate-100">AI Agent Workspace</h2>
          <p className="text-xs text-slate-400">
            Describe an operational problem. Multi-agent LangGraph orchestration plans, executes real diagnostic tools, verifies evidence, and proposes approval-gated remediation.
          </p>
        </div>

        {aiStatus && (
          <div
            data-testid="ai-engine-status-bar"
            className="rounded-md border border-[#222b38] bg-[#0f141c] px-3 py-2 text-[11px] flex flex-wrap items-center gap-2"
          >
            <span className="text-slate-400">Engine:</span>
            <span className="font-mono font-semibold text-slate-100">{aiStatus.active_provider}</span>
            <span className="text-slate-600">·</span>
            <span className="text-slate-400">Model:</span>
            <span className="font-mono text-blue-400">{aiStatus.model}</span>
            <StatusBadge
              status={aiStatus.api_key_configured ? "ok" : "warn"}
              label={aiStatus.api_key_configured ? "GEMINI READY" : "LOCAL FALLBACK"}
            />
          </div>
        )}
      </div>

      {/* Unavailable Evidence Gate for Personal Workspaces */}
      {!canInvestigate && (
        <div
          data-testid="investigation-disabled-banner"
          className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4 text-xs text-amber-200 space-y-2"
        >
          <div className="flex items-center gap-2 font-semibold text-amber-300">
            <AlertTriangle className="h-4 w-4" />
            <span>Real incident investigation is disabled: no infrastructure or telemetry sources are connected.</span>
          </div>
          {!activeProjectId ? (
            <p className="text-amber-200/80">Create a project first, then connect an integration or ingest OpenTelemetry data.</p>
          ) : (
            <div className="space-y-1 text-[11px] text-amber-200/80">
              <div>Missing Evidence: {(readiness?.missing_evidence || ["infrastructure_resources", "logs", "metrics", "traces"]).join(", ")}</div>
              <div>Unavailable Integrations: {(readiness?.unavailable_integrations || ["prometheus", "loki", "github", "docker"]).join(", ")}</div>
            </div>
          )}
          <div className="flex gap-2 pt-1">
            <button
              type="button"
              onClick={() => setActiveSection("integrations")}
              className="rounded border border-amber-500/40 bg-amber-500/15 hover:bg-amber-500/25 px-3 py-1 text-[11px] font-medium text-amber-200"
            >
              Connect Integrations
            </button>
          </div>
        </div>
      )}

      {/* Natural Language Task Input */}
      <Panel>
        <form onSubmit={runInvestigation} className="space-y-3">
          <div className="flex gap-2">
            <input
              type="text"
              value={prompt}
              disabled={!canInvestigate}
              onChange={(e) => setPrompt(e.target.value)}
              data-testid="agent-prompt-input"
              placeholder={
                isDemoProject
                  ? "Describe a demo scenario (e.g., Investigate why checkout-service is experiencing high latency)..."
                  : "Describe an operational issue once telemetry or integrations are connected..."
              }
              className="flex-1 rounded-md border border-[#222b38] bg-[#090c10] px-3.5 py-2 text-xs text-slate-100 disabled:opacity-50 focus:border-blue-500 focus:outline-none"
            />
            <button
              type="submit"
              disabled={running || !canInvestigate || !prompt.trim()}
              data-testid="run-investigation-btn"
              className="inline-flex items-center gap-2 rounded-md bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white transition"
            >
              {running ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
              <span>{running ? "Investigating..." : "Run Investigation"}</span>
            </button>
          </div>
          {isDemoProject && (
            <div className="flex flex-wrap gap-1.5">
              {DEMO_PROMPTS.map((p) => (
                <button
                  key={p}
                  type="button"
                  onClick={() => setPrompt(p)}
                  className="rounded border border-[#222b38] bg-[#090c10] hover:border-slate-600 px-2.5 py-1 text-[11px] text-slate-400 hover:text-slate-200 transition"
                >
                  {p}
                </button>
              ))}
            </div>
          )}
          {error && <p className="text-xs text-red-400">{error}</p>}
        </form>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-4 gap-4">
        {/* History Sidebar */}
        <Panel title="Investigation History" className="lg:col-span-1">
          <div className="space-y-2 max-h-[540px] overflow-y-auto">
            {history.map((t) => (
              <button
                key={t.id}
                type="button"
                onClick={() => setSelectedTask(t)}
                className={`w-full text-left rounded-md border p-2.5 transition ${
                  activeTask?.id === t.id
                    ? "border-blue-500/50 bg-[#161d28]"
                    : "border-[#222b38] bg-[#090c10] hover:border-slate-700"
                }`}
              >
                <div className="text-xs font-medium text-slate-200 line-clamp-2">{t.prompt}</div>
                <div className="mt-1.5 flex items-center justify-between">
                  <StatusBadge status={t.status} />
                  <span className="text-[10px] text-slate-500">
                    {Math.round((t.confidence_score || 0) * 100)}% conf
                  </span>
                </div>
              </button>
            ))}
            {history.length === 0 && (
              <p className="text-xs text-slate-500">No investigations yet.</p>
            )}
          </div>
        </Panel>

        {/* Execution & Report */}
        <div className="lg:col-span-3 space-y-4">
          {!activeTask ? (
            <Panel>
              <div className="py-12 text-center text-xs text-slate-400">
                Submit an operational problem above to launch a multi-agent investigation.
              </div>
            </Panel>
          ) : (
            <>
              {/* Agents Invoked & Plan */}
              <Panel
                title="Execution Plan & Orchestrated Agents"
                action={<StatusBadge status={activeTask.status} />}
              >
                <div className="flex flex-wrap gap-1.5 mb-3">
                  {(activeTask.selected_agents_json || []).map((ag) => (
                    <span
                      key={ag}
                      className="inline-flex items-center gap-1 rounded border border-blue-500/30 bg-blue-500/10 px-2 py-0.5 text-[11px] text-blue-300"
                    >
                      <Bot className="h-3 w-3" />
                      {ag}
                    </span>
                  ))}
                </div>
                <div className="space-y-2">
                  {(activeTask.steps || []).map((step) => (
                    <div
                      key={step.id}
                      data-testid={`agent-step-${step.step_order}`}
                      className="rounded-md border border-[#222b38] bg-[#090c10] p-3 space-y-1.5"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2 text-xs">
                          <span className="font-mono text-slate-500">#{step.step_order}</span>
                          <span className="font-semibold text-slate-200">{step.tool_name}</span>
                          <span className="text-slate-400">({step.agent_name})</span>
                        </div>
                        <StatusBadge status={step.status} />
                      </div>
                      <p className="text-xs text-slate-300">{step.action}</p>
                      <p className="text-[11px] text-slate-500">Reason: {step.reason}</p>
                      {step.error_message && (
                        <p className="text-[11px] text-red-400">Error: {step.error_message}</p>
                      )}
                      <details className="text-[11px] text-slate-400">
                        <summary className="cursor-pointer hover:text-slate-200">
                          Inspect Tool Output
                        </summary>
                        <pre className="mt-1.5 max-h-40 overflow-auto rounded bg-[#0c1016] p-2 font-mono text-[10px] text-slate-300">
                          {JSON.stringify(step.result_json, null, 2)}
                        </pre>
                      </details>
                    </div>
                  ))}
                </div>
              </Panel>

              {/* Approval Gate */}
              {pendingApproval && (
                <Panel
                  title="Approval Required Before Remediation"
                  action={<ShieldAlert className="h-4 w-4 text-amber-400" />}
                >
                  <div className="space-y-3">
                    <div>
                      <div className="text-sm font-semibold text-slate-100">
                        {pendingApproval.title}
                      </div>
                      <p className="text-xs text-slate-300 mt-1">
                        {pendingApproval.description}
                      </p>
                      <p className="text-xs text-amber-300 mt-1">
                        Impact: {pendingApproval.impact_summary}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        data-testid="approve-remediation-btn"
                        onClick={() => handleApprovalDecision(pendingApproval.id, "approve")}
                        className="inline-flex items-center gap-1.5 rounded-md bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        <span>Approve & Execute</span>
                      </button>
                      <button
                        type="button"
                        onClick={() => handleApprovalDecision(pendingApproval.id, "reject")}
                        className="inline-flex items-center gap-1.5 rounded-md border border-red-500/40 bg-red-500/10 hover:bg-red-500/20 px-3 py-1.5 text-xs font-medium text-red-300"
                      >
                        <XCircle className="h-3.5 w-3.5" />
                        <span>Reject</span>
                      </button>
                    </div>
                  </div>
                </Panel>
              )}

              {/* Final Investigation Report */}
              {activeTask.report_json?.root_cause && (
                <Panel
                  title="Verified Investigation Report"
                  subtitle={`Verification: ${activeTask.report_json.verification_status} · Confidence: ${Math.round((activeTask.confidence_score || 0) * 100)}% · Engine: ${activeTask.report_json.llm_provider}${activeTask.report_json.llm_model ? ` (${activeTask.report_json.llm_model})` : ""}`}
                  action={<StatusBadge status={activeTask.report_json.verification_status || "verified"} />}
                >
                  <div className="space-y-4 text-xs" data-testid="investigation-report">
                    {activeTask.report_json.fallback_used && activeTask.report_json.fallback_reason && (
                      <div className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200">
                        Fallback Active ({activeTask.report_json.ai_error_category || "fallback"}): {activeTask.report_json.fallback_reason}
                      </div>
                    )}
                    <div>
                      <div className="font-semibold text-slate-400 uppercase text-[10px]">
                        Root Cause
                      </div>
                      <p className="mt-1 text-sm text-slate-100">
                        {activeTask.report_json.root_cause}
                      </p>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div>
                        <div className="font-semibold text-slate-400 uppercase text-[10px]">
                          Supporting Evidence
                        </div>
                        <ul className="mt-1.5 space-y-1 list-disc list-inside text-slate-300">
                          {(activeTask.report_json.supporting_evidence || []).map((ev, idx) => (
                            <li key={idx}>{ev}</li>
                          ))}
                        </ul>
                      </div>
                      <div className="space-y-3">
                        <div>
                          <div className="font-semibold text-slate-400 uppercase text-[10px]">
                            Recommended Solution
                          </div>
                          <p className="mt-1 text-slate-200">
                            {activeTask.report_json.recommended_solution}
                          </p>
                        </div>
                        <div>
                          <div className="font-semibold text-slate-400 uppercase text-[10px]">
                            Risk Assessment
                          </div>
                          <p className="mt-1 text-amber-300">
                            {activeTask.report_json.risk_assessment}
                          </p>
                        </div>
                        <div>
                          <div className="font-semibold text-slate-400 uppercase text-[10px]">
                            Affected Services
                          </div>
                          <div className="mt-1 flex flex-wrap gap-1">
                            {(activeTask.report_json.affected_services || []).map((s) => (
                              <span
                                key={s}
                                className="rounded border border-[#222b38] bg-[#090c10] px-2 py-0.5 text-[11px] text-slate-300"
                              >
                                {s}
                              </span>
                            ))}
                          </div>
                        </div>
                      </div>
                    </div>

                    {(activeTask.report_json.follow_up_questions || []).length > 0 && (
                      <div className="pt-2 border-t border-[#222b38]">
                        <div className="font-semibold text-slate-400 uppercase text-[10px] mb-1.5">
                          Suggested Follow-Up Questions
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {(activeTask.report_json.follow_up_questions || []).map((q, idx) => (
                            <button
                              key={idx}
                              type="button"
                              onClick={() => setPrompt(q)}
                              className="rounded border border-[#222b38] bg-[#090c10] hover:border-blue-500/50 px-2.5 py-1 text-[11px] text-slate-300 transition"
                            >
                              {q}
                            </button>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </Panel>
              )}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
