"use client";

import React from "react";
import { AlertTriangle, Loader2 } from "lucide-react";

export function Panel({
  children,
  className = "",
  title,
  subtitle,
  action,
}: {
  children: React.ReactNode;
  className?: string;
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
}) {
  return (
    <div
      className={`rounded-lg border border-[#222b38] bg-[#0f141c] ${className}`}
    >
      {(title || action) && (
        <div className="flex items-center justify-between border-b border-[#222b38] px-4 py-3">
          <div>
            {title && (
              <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
            )}
            {subtitle && (
              <p className="text-xs text-slate-400 mt-0.5">{subtitle}</p>
            )}
          </div>
          {action}
        </div>
      )}
      <div className="p-4">{children}</div>
    </div>
  );
}

export function StatusBadge({
  status,
  label,
}: {
  status: string;
  label?: string;
}) {
  const s = (status || "").toLowerCase();
  let cls = "border-slate-700 bg-slate-800/70 text-slate-300";

  if (
    ["healthy", "ok", "connected", "succeeded", "completed", "resolved", "closed", "executed", "verified"].includes(s)
  ) {
    cls = "border-emerald-500/30 bg-emerald-500/10 text-emerald-400";
  } else if (
    ["degraded", "warn", "warning", "pending", "awaiting_approval", "investigating", "medium", "partial_evidence", "demo"].includes(s)
  ) {
    cls = "border-amber-500/30 bg-amber-500/10 text-amber-400";
  } else if (
    ["critical", "down", "failed", "error", "open", "high", "rejected", "confirmed_incident"].includes(s)
  ) {
    cls = "border-red-500/30 bg-red-500/10 text-red-400";
  } else if (["running", "executing", "planning", "in_progress", "info", "observed_anomaly"].includes(s)) {
    cls = "border-sky-500/30 bg-sky-500/10 text-sky-400";
  }

  return (
    <span
      className={`inline-flex items-center rounded px-2 py-0.5 text-[11px] font-medium uppercase tracking-wider border ${cls}`}
    >
      {label || status}
    </span>
  );
}

export function LoadingState({ message = "Loading telemetry..." }: { message?: string }) {
  return (
    <div className="flex items-center justify-center py-12 text-slate-400 gap-2 text-sm">
      <Loader2 className="h-4 w-4 animate-spin text-blue-400" />
      <span>{message}</span>
    </div>
  );
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-4 text-sm text-red-300 flex items-center gap-2">
      <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />
      <span>{message}</span>
    </div>
  );
}

export function EmptyState({
  title,
  description,
}: {
  title: string;
  description: string;
}) {
  return (
    <div className="rounded-lg border border-dashed border-[#222b38] bg-[#0c1016] p-8 text-center">
      <p className="text-sm font-medium text-slate-200">{title}</p>
      <p className="mt-1 text-xs text-slate-400">{description}</p>
    </div>
  );
}
