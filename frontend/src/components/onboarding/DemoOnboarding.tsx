"use client";

import React, { useEffect } from "react";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Compass,
  Play,
  RotateCcw,
  SkipForward,
  Sparkles,
  X,
} from "lucide-react";
import { motion, AnimatePresence } from "framer-motion";
import { useAppStore } from "@/stores/appStore";
import type { NavSection } from "@/types";

export interface OnboardingState {
  eligible: boolean;
  status: "not_started" | "in_progress" | "completed" | "skipped" | "not_applicable";
  current_step: number;
}

interface TourStep {
  step: number;
  title: string;
  section: NavSection;
  summary: string;
  actions: string[];
  note?: string;
  examplePrompt?: string;
}

export const TOUR_STEPS: TourStep[] = [
  {
    step: 1,
    title: "Command Center",
    section: "command-center",
    summary:
      "Your single operational overview showing overall health, active incidents, service availability, request latency, error rates, infrastructure utilization, SLO compliance, and recent agent investigations.",
    actions: [
      "Monitor overall system health and active incident counts",
      "Inspect latency & CPU telemetry charts and SLO error budgets",
      "Trigger isolated Chaos Scenarios (High Latency, Failed Deployment, DB Failure, etc.) in Demo Mode",
    ],
    note: "Demo metrics shown here are synthetic DEMO DATA designed for safe exploration.",
  },
  {
    step: 2,
    title: "AI Agent Workspace",
    section: "agent-workspace",
    summary:
      "Describe an operational problem in plain English. Specialized LangGraph agents collaborate to select diagnostic tools, collect real evidence, correlate findings with Gemini AI (with automatic local fallback), and verify the report.",
    actions: [
      "Submit natural-language investigations and inspect every tool call",
      "Review Gemini reasoning, confidence score, and independent VerificationAgent status",
      "Review proposed remediations — recommendations are never automatically executed without your approval",
    ],
    examplePrompt: "Investigate why checkout-service is experiencing high latency.",
  },
  {
    step: 3,
    title: "Observability Center",
    section: "observability",
    summary:
      "Inspect logs, metrics, distributed traces, endpoint performance, slow database queries, and statistical anomalies across your services.",
    actions: [
      "Search and filter logs by severity and service",
      "Inspect OpenTelemetry trace spans and slow downstream operations",
      "Check Prometheus, Loki, and OpenTelemetry source readiness",
    ],
    note: "In personal workspaces, real telemetry must be ingested via OTLP or connected integrations before project data appears.",
  },
  {
    step: 4,
    title: "Infrastructure & Digital Twin",
    section: "infrastructure",
    summary:
      "Explore an interactive service topology map and resource inventory showing gateways, microservices, workers, databases, caches, and their dependencies.",
    actions: [
      "Zoom, pan, and click any node to inspect CPU, memory, latency, and error rates",
      "See active incident overlays and high-latency dependency links",
      "Filter the infrastructure inventory by resource type",
    ],
  },
  {
    step: 5,
    title: "Incident Intelligence",
    section: "incidents",
    summary:
      "Track active and historical operational incidents from detection through root-cause identification and resolution.",
    actions: [
      "Create incidents and classify severity (critical, high, medium, low)",
      "Transition incident lifecycle states (OPEN → INVESTIGATING → IDENTIFIED → RESOLVED → CLOSED)",
      "Correlate incidents with affected services and AI root-cause findings",
    ],
  },
  {
    step: 6,
    title: "Deployment Intelligence",
    section: "deployments",
    summary:
      "Review deployment history, release status, repository & commit references, configuration diffs, and blast-radius impact analysis.",
    actions: [
      "Inspect recent releases and failed rollouts",
      "Run Change Impact Analysis to view impacted downstream services and config diffs",
      "Review rollback proposals before taking action",
    ],
    note: "If GitHub or deployment data is not connected for a project, AI OPS explicitly reports it as NOT_AVAILABLE.",
  },
  {
    step: 7,
    title: "Security Center",
    section: "security",
    summary:
      "Scan project dependencies against the live OSV (Open Source Vulnerabilities) database and review redacted security configuration findings.",
    actions: [
      "Run a live OSV dependency vulnerability scan",
      "Review CVE severity, affected package versions, and recommended upgrades",
      "Inspect secret-exposure alerts with sensitive values safely redacted",
    ],
  },
  {
    step: 8,
    title: "SRE Intelligence",
    section: "sre",
    summary:
      "Track Service Level Indicators (SLIs), Service Level Objectives (SLOs), error budget burn, availability, MTTR, and statistical metric anomalies.",
    actions: [
      "Monitor error budget remaining per service",
      "Review statistical baseline z-score anomalies",
      "Inspect incident frequency and resolution metrics",
    ],
    note: "Only calculated metrics are computed from real timestamps; placeholder values like demo MTTD are not live calculations.",
  },
  {
    step: 9,
    title: "Integrations Center",
    section: "integrations",
    summary:
      "Connect and test modular adapters for GitHub, OSV, Prometheus, Grafana Loki, Docker Engine, and OpenTelemetry Collector (plus Gemini AI in the Agent Workspace).",
    actions: [
      "Configure repository or endpoint URLs and test live connectivity",
      "Inspect least-privilege permissions and redacted configuration status",
    ],
    note: "A green CONNECTED badge only confirms reachability/auth — verify separately that (1) Connected, (2) Auth verified, (3) Connection tested, (4) Data retrieved, (5) Data ingested, and (6) Data is available to AI agents.",
  },
  {
    step: 10,
    title: "Approval & Remediation",
    section: "remediation",
    summary:
      "Review proposed remediation actions generated by AI investigations. Every consequential change requires explicit human approval and records post-action verification.",
    actions: [
      "Inspect the proposed action, risk assessment, and expected impact",
      "Approve & Execute or Reject proposals (RBAC enforced)",
      "Verify post-action health checks and audit records",
    ],
  },
  {
    step: 11,
    title: "Audit & Analytics",
    section: "audit",
    summary:
      "Review the immutable Audit Center trail of logins, investigations, approvals, and integration changes, or export Analytics reports in CSV and PDF.",
    actions: [
      "Inspect who performed each action, when, and whether it succeeded",
      "Switch to Analytics to download CSV or PDF operational summaries",
    ],
  },
  {
    step: 12,
    title: "Ready to Explore",
    section: "command-center",
    summary:
      "You now know the basics of AI OPS. Start with the Command Center, explore the demo infrastructure, and run your first AI investigation.",
    actions: [
      "Trigger a Chaos Scenario in Command Center or run an investigation in AI Agent Workspace",
      "You can reopen this guided tour anytime from the Guided Tour button in the top bar",
    ],
  },
];

export function DemoOnboarding({
  onboarding,
  onUpdate,
}: {
  onboarding: OnboardingState;
  onUpdate: (status: OnboardingState["status"], step: number) => Promise<void>;
}) {
  const { setActiveSection } = useAppStore();

  const isWelcome = onboarding.status === "not_started" && onboarding.current_step === 0;
  const isTour = onboarding.status === "in_progress" && onboarding.current_step >= 1 && onboarding.current_step <= 12;
  const stepData = TOUR_STEPS.find((s) => s.step === onboarding.current_step) || TOUR_STEPS[0];

  useEffect(() => {
    if (isTour && stepData) {
      setActiveSection(stepData.section);
    }
  }, [isTour, stepData, setActiveSection]);

  useEffect(() => {
    if (!isTour) return;
    function onKeyDown(e: KeyboardEvent) {
      if (e.key === "Escape") {
        onUpdate("skipped", onboarding.current_step);
      } else if (e.key === "ArrowRight") {
        if (onboarding.current_step < 12) {
          onUpdate("in_progress", onboarding.current_step + 1);
        } else {
          onUpdate("completed", 12);
        }
      } else if (e.key === "ArrowLeft" && onboarding.current_step > 1) {
        onUpdate("in_progress", onboarding.current_step - 1);
      }
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [isTour, onboarding.current_step, onUpdate]);

  if (!onboarding.eligible) return null;

  return (
    <AnimatePresence>
      {isWelcome && (
        <motion.div
          key="welcome"
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          data-testid="demo-welcome-screen"
          className="fixed inset-0 z-50 bg-[#090c10]/95 backdrop-blur-md flex items-center justify-center p-6"
        >
          <motion.div
            initial={{ y: 16, opacity: 0 }}
            animate={{ y: 0, opacity: 1 }}
            className="w-full max-w-2xl rounded-xl border border-blue-500/30 bg-[#0f141c] p-8 shadow-2xl space-y-6"
          >
            <div className="inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-[11px] font-semibold tracking-wider text-blue-400">
              <Sparkles className="h-3.5 w-3.5" />
              <span>DEMO WORKSPACE ONBOARDING</span>
            </div>

            <div className="space-y-2">
              <h1 className="text-3xl font-bold tracking-tight text-slate-100">
                HEY, WELCOME TO AI + DEVOPS!
              </h1>
              <p className="text-base font-semibold text-blue-400">
                Welcome to AI OPS
              </p>
              <p className="text-sm text-slate-300">
                Your Autonomous AI Operations &amp; Infrastructure Intelligence Platform.
              </p>
            </div>

            <div className="rounded-lg border border-[#222b38] bg-[#090c10] p-4 space-y-2.5 text-xs leading-relaxed text-slate-300">
              <p>
                AI OPS brings AI agents, DevOps, observability, infrastructure intelligence, security analysis, and SRE workflows together in one platform.
              </p>
              <p>
                Instead of manually checking multiple tools to understand an operational problem, you can use AI agents to investigate issues, collect evidence, identify possible root causes, recommend solutions, and verify their findings.
              </p>
              <p className="text-slate-400">
                Explore how it works through this interactive guided tour.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-3 pt-1">
              <button
                type="button"
                data-testid="start-guided-tour-btn"
                onClick={() => onUpdate("in_progress", 1)}
                className="inline-flex items-center gap-2 rounded-md bg-blue-600 hover:bg-blue-500 px-5 py-2.5 text-xs font-semibold text-white transition"
              >
                <Play className="h-3.5 w-3.5" />
                <span>Start Guided Tour</span>
              </button>
              <button
                type="button"
                data-testid="skip-welcome-tour-btn"
                onClick={() => onUpdate("skipped", 0)}
                className="inline-flex items-center gap-2 rounded-md border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-4 py-2.5 text-xs font-medium text-slate-300 transition"
              >
                <span>Skip Tour</span>
              </button>
              <button
                type="button"
                data-testid="explore-platform-btn"
                onClick={() => onUpdate("skipped", 0)}
                className="inline-flex items-center gap-2 rounded-md border border-[#222b38] bg-[#090c10] hover:bg-[#161d28] px-4 py-2.5 text-xs font-medium text-slate-400 hover:text-slate-200 transition"
              >
                <Compass className="h-3.5 w-3.5" />
                <span>Explore Platform</span>
              </button>
            </div>
          </motion.div>
        </motion.div>
      )}

      {isTour && (
        <motion.div
          key={`tour-${stepData.step}`}
          initial={{ y: 12, opacity: 0 }}
          animate={{ y: 0, opacity: 1 }}
          exit={{ y: 12, opacity: 0 }}
          data-testid="demo-tour-overlay"
          className="fixed bottom-5 right-5 z-50 w-full max-w-md rounded-xl border border-blue-500/40 bg-[#0f141c]/95 backdrop-blur-md shadow-2xl p-5 space-y-3.5"
        >
          {/* Header & Progress */}
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="rounded bg-blue-600/20 border border-blue-500/30 px-2 py-0.5 text-[11px] font-semibold text-blue-300">
                Step {stepData.step} of {TOUR_STEPS.length}
              </span>
              <span className="text-xs font-semibold text-slate-100">
                {stepData.title}
              </span>
            </div>
            <button
              type="button"
              data-testid="tour-close-btn"
              onClick={() => onUpdate("skipped", stepData.step)}
              title="Close tour"
              className="text-slate-400 hover:text-slate-200"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          <div className="h-1 w-full rounded-full bg-[#161d28] overflow-hidden">
            <div
              className="h-full bg-blue-500 transition-all duration-300"
              style={{ width: `${(stepData.step / TOUR_STEPS.length) * 100}%` }}
            />
          </div>

          <p className="text-xs leading-relaxed text-slate-300">{stepData.summary}</p>

          <ul className="space-y-1 text-[11px] text-slate-400 list-disc list-inside">
            {stepData.actions.map((act, i) => (
              <li key={i}>{act}</li>
            ))}
          </ul>

          {stepData.examplePrompt && (
            <div className="rounded border border-[#222b38] bg-[#090c10] px-3 py-2 text-[11px]">
              <span className="text-slate-500">Example prompt: </span>
              <span className="font-mono text-blue-300">&quot;{stepData.examplePrompt}&quot;</span>
            </div>
          )}

          {stepData.note && (
            <div className="rounded border border-amber-500/30 bg-amber-500/10 px-3 py-2 text-[11px] text-amber-200">
              {stepData.note}
            </div>
          )}

          {/* Controls */}
          {stepData.step < 12 ? (
            <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#222b38]">
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  data-testid="tour-prev-btn"
                  disabled={stepData.step <= 1}
                  onClick={() => onUpdate("in_progress", stepData.step - 1)}
                  className="inline-flex items-center gap-1 rounded border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] disabled:opacity-40 px-2.5 py-1.5 text-[11px] text-slate-200"
                >
                  <ArrowLeft className="h-3 w-3" />
                  <span>Previous</span>
                </button>
                <button
                  type="button"
                  data-testid="tour-skip-step-btn"
                  onClick={() => onUpdate("in_progress", stepData.step + 1)}
                  className="inline-flex items-center gap-1 rounded border border-[#222b38] bg-[#090c10] hover:bg-[#161d28] px-2.5 py-1.5 text-[11px] text-slate-400 hover:text-slate-200"
                >
                  <SkipForward className="h-3 w-3" />
                  <span>Skip Step</span>
                </button>
              </div>

              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  data-testid="tour-skip-all-btn"
                  onClick={() => onUpdate("skipped", stepData.step)}
                  className="rounded px-2 py-1.5 text-[11px] text-slate-400 hover:text-slate-200"
                >
                  Skip Tour
                </button>
                <button
                  type="button"
                  data-testid="tour-next-btn"
                  onClick={() => onUpdate("in_progress", stepData.step + 1)}
                  className="inline-flex items-center gap-1 rounded bg-blue-600 hover:bg-blue-500 px-3 py-1.5 text-[11px] font-semibold text-white"
                >
                  <span>Next</span>
                  <ArrowRight className="h-3 w-3" />
                </button>
              </div>
            </div>
          ) : (
            <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-[#222b38]">
              <button
                type="button"
                data-testid="tour-finish-btn"
                onClick={async () => {
                  await onUpdate("completed", 12);
                  setActiveSection("command-center");
                }}
                className="inline-flex items-center gap-1.5 rounded bg-emerald-600 hover:bg-emerald-500 px-3 py-1.5 text-[11px] font-semibold text-white"
              >
                <CheckCircle2 className="h-3.5 w-3.5" />
                <span>Finish</span>
              </button>
              <button
                type="button"
                onClick={async () => {
                  await onUpdate("completed", 12);
                  setActiveSection("command-center");
                }}
                className="rounded border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-2.5 py-1.5 text-[11px] text-slate-200"
              >
                Go to Command Center
              </button>
              <button
                type="button"
                onClick={async () => {
                  await onUpdate("completed", 12);
                  setActiveSection("agent-workspace");
                }}
                className="rounded border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-2.5 py-1.5 text-[11px] text-slate-200"
              >
                Open AI Agent Workspace
              </button>
              <button
                type="button"
                data-testid="tour-restart-inside-btn"
                onClick={() => onUpdate("in_progress", 1)}
                className="inline-flex items-center gap-1 rounded border border-[#222b38] bg-[#090c10] hover:bg-[#161d28] px-2.5 py-1.5 text-[11px] text-slate-300"
              >
                <RotateCcw className="h-3 w-3" />
                <span>Restart Guided Tour</span>
              </button>
            </div>
          )}
        </motion.div>
      )}
    </AnimatePresence>
  );
}
