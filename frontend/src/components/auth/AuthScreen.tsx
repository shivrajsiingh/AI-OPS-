"use client";

import React, { useState } from "react";
import { ShieldCheck, Terminal, Play, Loader2 } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";

export function AuthScreen() {
  const setAuth = useAppStore((s) => s.setAuth);
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [orgName, setOrgName] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    try {
      const path = mode === "login" ? "/auth/login" : "/auth/register";
      const body =
        mode === "login"
          ? { email, password }
          : {
              email,
              password,
              full_name: fullName,
              organization_name: orgName || undefined,
            };
      const res = await apiFetch(path, {
        method: "POST",
        body: JSON.stringify(body),
      });
      setAuth(res.access_token, res.user, res.organizations);
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setLoading(false);
    }
  }

  async function handleDemoLogin() {
    setLoading(true);
    setError(null);
    try {
      const res = await apiFetch("/auth/demo-login", { method: "POST" });
      setAuth(res.access_token, res.user, res.organizations);
    } catch (err: any) {
      setError(err.message || "Failed to start Judge Demo workspace");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#090c10] flex items-center justify-center p-6">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center space-y-2">
          <div className="inline-flex items-center gap-2 rounded-md border border-[#222b38] bg-[#0f141c] px-3 py-1.5 text-xs font-medium text-blue-400">
            <Terminal className="h-3.5 w-3.5" />
            <span>AUTONOMOUS AI OPERATIONS PLATFORM</span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-100">
            AI OPS Command Center
          </h1>
          <p className="text-xs text-slate-400">
            Investigate incidents, correlate telemetry, and verify remediations with multi-agent intelligence.
          </p>
        </div>

        <div className="rounded-lg border border-blue-500/30 bg-[#0f141c] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold text-slate-100">
                Judge Demo Workspace
              </p>
              <p className="text-[11px] text-slate-400">
                Isolated preloaded microservices, chaos scenarios & live agent tools.
              </p>
            </div>
            <ShieldCheck className="h-5 w-5 text-blue-400 shrink-0" />
          </div>
          <button
            type="button"
            onClick={handleDemoLogin}
            disabled={loading}
            data-testid="demo-login-btn"
            className="w-full flex items-center justify-center gap-2 rounded-md bg-blue-600 hover:bg-blue-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white transition"
          >
            {loading ? (
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <Play className="h-3.5 w-3.5" />
            )}
            <span>Launch One-Click Demo Workspace</span>
          </button>
        </div>

        <div className="rounded-lg border border-[#222b38] bg-[#0f141c] p-5 space-y-4">
          <div className="flex border-b border-[#222b38] text-xs">
            <button
              type="button"
              onClick={() => setMode("login")}
              className={`flex-1 pb-2.5 font-medium border-b-2 transition ${
                mode === "login"
                  ? "border-blue-500 text-slate-100"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              Sign In
            </button>
            <button
              type="button"
              onClick={() => setMode("register")}
              className={`flex-1 pb-2.5 font-medium border-b-2 transition ${
                mode === "register"
                  ? "border-blue-500 text-slate-100"
                  : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              Create Account
            </button>
          </div>

          {error && (
            <div className="rounded border border-red-500/30 bg-red-500/10 px-3 py-2 text-xs text-red-300">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-3">
            {mode === "register" && (
              <>
                <div>
                  <label className="block text-[11px] font-medium text-slate-400 mb-1">
                    Full Name
                  </label>
                  <input
                    type="text"
                    required
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    placeholder="Alex Rivera"
                    className="w-full rounded-md border border-[#222b38] bg-[#090c10] px-3 py-2 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-[11px] font-medium text-slate-400 mb-1">
                    Organization Name
                  </label>
                  <input
                    type="text"
                    value={orgName}
                    onChange={(e) => setOrgName(e.target.value)}
                    placeholder="Acme Cloud Engineering"
                    className="w-full rounded-md border border-[#222b38] bg-[#090c10] px-3 py-2 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
                  />
                </div>
              </>
            )}

            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">
                Work Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="engineer@company.com"
                className="w-full rounded-md border border-[#222b38] bg-[#090c10] px-3 py-2 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-[11px] font-medium text-slate-400 mb-1">
                Password
              </label>
              <input
                type="password"
                required
                minLength={8}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="Minimum 8 characters"
                className="w-full rounded-md border border-[#222b38] bg-[#090c10] px-3 py-2 text-xs text-slate-100 focus:border-blue-500 focus:outline-none"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-md border border-[#222b38] bg-[#161d28] hover:bg-[#1e2736] px-4 py-2 text-xs font-semibold text-slate-100 transition"
            >
              {mode === "login" ? "Sign In" : "Create Organization & Account"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
