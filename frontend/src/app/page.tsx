"use client";

import React, { useEffect, useState } from "react";
import { useAppStore } from "@/stores/appStore";
import { AuthScreen } from "@/components/auth/AuthScreen";
import { AppShell } from "@/components/layout/AppShell";
import { CommandCenterView } from "@/features/CommandCenterView";
import { AgentWorkspaceView } from "@/features/AgentWorkspaceView";
import { InfrastructureView } from "@/features/InfrastructureView";
import { ObservabilityView } from "@/features/ObservabilityView";
import {
  AnalyticsView,
  AuditView,
  DeploymentsView,
  IncidentsView,
  IntegrationsView,
  MemoryView,
  RemediationView,
  SecurityView,
  SettingsView,
  SREView,
} from "@/features/OperationsModulesView";

export default function HomePage() {
  const [hydrated, setHydrated] = useState(false);
  const token = useAppStore((s) => s.token);
  const activeSection = useAppStore((s) => s.activeSection);

  useEffect(() => {
    setHydrated(true);
  }, []);

  if (!hydrated) {
    return (
      <div className="min-h-screen bg-[#090c10] flex items-center justify-center text-xs text-slate-500">
        Initializing AI OPS...
      </div>
    );
  }

  if (!token) {
    return <AuthScreen />;
  }

  return (
    <AppShell>
      {activeSection === "command-center" && <CommandCenterView />}
      {activeSection === "agent-workspace" && <AgentWorkspaceView />}
      {activeSection === "infrastructure" && <InfrastructureView />}
      {activeSection === "observability" && <ObservabilityView />}
      {activeSection === "incidents" && <IncidentsView />}
      {activeSection === "deployments" && <DeploymentsView />}
      {activeSection === "security" && <SecurityView />}
      {activeSection === "sre" && <SREView />}
      {activeSection === "remediation" && <RemediationView />}
      {activeSection === "analytics" && <AnalyticsView />}
      {activeSection === "memory" && <MemoryView />}
      {activeSection === "integrations" && <IntegrationsView />}
      {activeSection === "audit" && <AuditView />}
      {activeSection === "settings" && <SettingsView />}
    </AppShell>
  );
}
