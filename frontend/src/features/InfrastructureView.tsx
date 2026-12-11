"use client";

import React, { useMemo, useState } from "react";
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  type Edge,
  type Node,
} from "reactflow";
import "reactflow/dist/style.css";
import { useQuery } from "@tanstack/react-query";
import { apiFetch } from "@/lib/api";
import { useAppStore } from "@/stores/appStore";
import { EmptyState, LoadingState, Panel, StatusBadge } from "@/components/ui/Primitives";

export function InfrastructureView() {
  const { token, activeOrgId, activeProjectId } = useAppStore();
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [filterType, setFilterType] = useState<string>("all");

  const { data, isLoading } = useQuery({
    queryKey: ["topology", activeOrgId, activeProjectId],
    queryFn: () =>
      apiFetch(`/orgs/${activeOrgId}/projects/${activeProjectId}/topology`, { token }),
    enabled: !!token && !!activeOrgId && !!activeProjectId,
  });

  const resources = data?.resources || [];
  const rawEdges = data?.edges || [];

  const filteredResources = useMemo(
    () =>
      filterType === "all"
        ? resources
        : resources.filter((r: any) => r.resource_type === filterType),
    [resources, filterType]
  );

  const nodes: Node[] = useMemo(() => {
    return filteredResources.map((r: any, idx: number) => {
      const col = idx % 3;
      const row = Math.floor(idx / 3);
      const borderColor =
        r.status === "down"
          ? "#ef4444"
          : r.status === "degraded"
          ? "#f59e0b"
          : "#10b981";
      return {
        id: r.id,
        position: { x: 60 + col * 260, y: 40 + row * 150 },
        data: {
          label: (
            <div className="text-left min-w-[165px]">
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-100">{r.name}</span>
                {r.has_active_incident && (
                  <span className="h-2 w-2 rounded-full bg-red-500" title="Active Incident" />
                )}
              </div>
              <div className="text-[10px] text-slate-400 mt-0.5">
                {r.resource_type} · {r.provider}
              </div>
              <div className="text-[10px] text-slate-300 mt-1">
                CPU {r.cpu_pct}% · {r.latency_ms}ms · {r.status.toUpperCase()}
              </div>
            </div>
          ),
        },
        style: {
          background: "#0f141c",
          color: "#e6edf3",
          border: `1px solid ${borderColor}`,
          borderRadius: 8,
          padding: 10,
        },
      };
    });
  }, [filteredResources]);

  const edges: Edge[] = useMemo(() => {
    const visibleIds = new Set(filteredResources.map((r: any) => r.id));
    return rawEdges
      .filter((e: any) => visibleIds.has(e.source) && visibleIds.has(e.target))
      .map((e: any) => ({
        id: e.id,
        source: e.source,
        target: e.target,
        label: `${e.protocol} (${e.latency_ms}ms)`,
        animated: e.latency_ms > 250,
        style: { stroke: e.latency_ms > 250 ? "#f59e0b" : "#475569" },
        labelStyle: { fill: "#94a3b8", fontSize: 10 },
      }));
  }, [rawEdges, filteredResources]);

  const selectedResource = resources.find((r: any) => r.id === selectedNodeId);

  if (isLoading) return <LoadingState message="Loading Digital Twin & Topology..." />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-semibold text-slate-100">
              Infrastructure & Digital Twin
            </h2>
            {data?.is_demo && <StatusBadge status="demo" label="DEMO DATA" />}
          </div>
          <p className="text-xs text-slate-400">
            Interactive service dependency graph, incident overlays, and resource inventory.
          </p>
        </div>

        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value)}
          className="rounded-md border border-[#222b38] bg-[#0f141c] px-3 py-1.5 text-xs text-slate-200"
        >
          <option value="all">All Resource Types</option>
          <option value="gateway">Gateway</option>
          <option value="service">Service</option>
          <option value="worker">Worker</option>
          <option value="database">Database</option>
          <option value="cache">Cache</option>
        </select>
      </div>

      {resources.length === 0 ? (
        <EmptyState
          title="No Infrastructure Discovered"
          description="Connect Docker, Kubernetes, or OpenTelemetry integrations to discover resources."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          <Panel className="lg:col-span-2" title="Interactive Service Topology">
            <div className="h-[380px] rounded bg-[#090c10] border border-[#222b38]">
              <ReactFlow
                nodes={nodes}
                edges={edges}
                fitView
                onNodeClick={(_, node) => setSelectedNodeId(node.id)}
              >
                <Background color="#1e293b" gap={16} />
                <Controls />
                <MiniMap
                  nodeColor="#3b82f6"
                  maskColor="rgba(9,12,16,0.75)"
                  style={{ background: "#0f141c" }}
                />
              </ReactFlow>
            </div>
          </Panel>

          <Panel title="Resource Inspector">
            {selectedResource ? (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="text-sm font-semibold text-slate-100">
                    {selectedResource.name}
                  </span>
                  <StatusBadge status={selectedResource.status} />
                </div>
                <div className="grid grid-cols-2 gap-2 text-[11px]">
                  <div className="rounded bg-[#090c10] p-2 border border-[#222b38]">
                    <div className="text-slate-500">CPU</div>
                    <div className="font-semibold text-slate-200">{selectedResource.cpu_pct}%</div>
                  </div>
                  <div className="rounded bg-[#090c10] p-2 border border-[#222b38]">
                    <div className="text-slate-500">Memory</div>
                    <div className="font-semibold text-slate-200">{selectedResource.memory_pct}%</div>
                  </div>
                  <div className="rounded bg-[#090c10] p-2 border border-[#222b38]">
                    <div className="text-slate-500">Latency</div>
                    <div className="font-semibold text-slate-200">{selectedResource.latency_ms} ms</div>
                  </div>
                  <div className="rounded bg-[#090c10] p-2 border border-[#222b38]">
                    <div className="text-slate-500">Error Rate</div>
                    <div className="font-semibold text-slate-200">{selectedResource.error_rate_pct}%</div>
                  </div>
                </div>
                <div>
                  <div className="text-[10px] uppercase text-slate-500 font-semibold">Metadata</div>
                  <pre className="mt-1 rounded bg-[#090c10] border border-[#222b38] p-2 text-[10px] text-slate-300 overflow-auto">
                    {JSON.stringify(selectedResource.metadata, null, 2)}
                  </pre>
                </div>
              </div>
            ) : (
              <p className="text-xs text-slate-400">
                Click any node in the topology graph to inspect its dependencies, health, and metadata.
              </p>
            )}
          </Panel>
        </div>
      )}

      {/* Inventory Table */}
      <Panel title="Infrastructure Inventory">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#222b38] text-slate-400">
              <tr>
                <th className="py-2 pr-4">Name</th>
                <th className="py-2 pr-4">Type</th>
                <th className="py-2 pr-4">Provider</th>
                <th className="py-2 pr-4">Environment</th>
                <th className="py-2 pr-4">Status</th>
                <th className="py-2 pr-4">Latency</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#1a222d]">
              {filteredResources.map((r: any) => (
                <tr key={r.id} className="hover:bg-[#141a24]">
                  <td className="py-2 pr-4 font-medium text-slate-200">{r.name}</td>
                  <td className="py-2 pr-4 text-slate-400">{r.resource_type}</td>
                  <td className="py-2 pr-4 text-slate-400">{r.provider}</td>
                  <td className="py-2 pr-4 text-slate-400">{r.environment}</td>
                  <td className="py-2 pr-4"><StatusBadge status={r.status} /></td>
                  <td className="py-2 pr-4 text-slate-300">{r.latency_ms} ms</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>
    </div>
  );
}
