"use client";
import { useAuth } from "@/lib/auth";
import { useQuery } from "@tanstack/react-query";
import { monitoring } from "@/lib/api";
import Link from "next/link";

function MetricCard({ label, value, sub, color }: { label: string; value: string | number; sub?: string; color?: string }) {
  return (
    <div className="rounded-xl p-4 sm:p-5 transition-colors" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
      <p className="text-xs sm:text-sm text-zinc-400 mb-1">{label}</p>
      <p className={`text-xl sm:text-2xl font-bold font-mono tabular-nums ${color || "text-white"}`}>{value}</p>
      {sub && <p className="text-xs text-zinc-500 mt-1">{sub}</p>}
    </div>
  );
}

function StatusBadge({ status }: { status: string }) {
  const colors: Record<string, string> = {
    completed: "bg-green-500/10 text-green-400 border-green-500/20",
    failed: "bg-red-500/10 text-red-400 border-red-500/20",
    running: "bg-blue-500/10 text-blue-400 border-blue-500/20",
    queued: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  };
  return (
    <span className={`inline-flex px-2 py-0.5 rounded-full text-xs font-medium border ${colors[status] || "bg-zinc-800 text-zinc-400 border-zinc-700"}`}>
      {status}
    </span>
  );
}

export default function DashboardPage() {
  const { currentOrg } = useAuth();
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard", currentOrg?.id],
    queryFn: () => monitoring.dashboard(currentOrg!.id),
    enabled: !!currentOrg,
    refetchInterval: 30000,
  });

  if (!currentOrg) return null;

  return (
    <div>
      {/* Header */}
      <div className="mb-6 sm:mb-8">
        <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">Dashboard</h1>
        <p className="text-zinc-400 text-xs sm:text-sm mt-1">Welcome to {currentOrg.name}</p>
      </div>

      {/* Quick Actions */}
      <div className="flex flex-wrap sm:flex-nowrap gap-2.5 sm:gap-3 mb-6">
        <Link
          href="/agents/new"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors text-center w-full sm:w-auto"
        >
          + New Agent
        </Link>
        <Link
          href="/workflows/new"
          className="px-4 py-2 rounded-lg text-sm font-medium transition-colors text-center w-full sm:w-auto"
          style={{ background: "var(--secondary)", color: "var(--foreground)" }}
        >
          + New Workflow
        </Link>
      </div>

      {/* Metrics */}
      {isLoading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4 mb-8">
          {Array.from({ length: 6 }).map((_, i) => (
            <div key={i} className="rounded-xl p-4 sm:p-5 animate-pulse" style={{ background: "var(--card)" }}>
              <div className="h-4 bg-zinc-800 rounded w-20 mb-2" />
              <div className="h-7 bg-zinc-800 rounded w-16" />
            </div>
          ))}
        </div>
      ) : data ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-3 sm:gap-4 mb-8">
          <MetricCard label="Agents" value={data.agent_count} />
          <MetricCard label="Active" value={data.active_deployments} color="text-green-400" />
          <MetricCard label="Executions" value={data.total_executions} />
          <MetricCard label="Success Rate" value={`${data.success_rate}%`} color={data.success_rate > 90 ? "text-green-400" : "text-yellow-400"} />
          <MetricCard label="Avg Latency" value={`${Math.round(data.avg_latency_ms)}ms`} />
          <MetricCard label="Est. Cost" value={data.estimated_total_cost != null ? `$${data.estimated_total_cost.toFixed(4)}` : "Unknown"} />
        </div>
      ) : null}

      {/* Recent Executions */}
      <div className="rounded-xl" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <div className="p-4 border-b" style={{ borderColor: "var(--border)" }}>
          <h2 className="text-base sm:text-lg font-semibold text-white">Recent Executions</h2>
        </div>
        <div className="p-4">
          {!data?.recent_executions?.length ? (
            <div className="text-center py-8">
              <p className="text-zinc-500 text-xs sm:text-sm">No executions yet. Create and run an agent to see activity here.</p>
              <Link href="/agents" className="text-indigo-400 hover:text-indigo-300 text-sm mt-2 inline-block">
                Go to Agents →
              </Link>
            </div>
          ) : (
            <div className="overflow-x-auto -mx-4 sm:mx-0 px-4 sm:px-0">
              <table className="w-full text-xs sm:text-sm min-w-[560px]">
                <thead>
                  <tr className="text-zinc-400 text-left border-b" style={{ borderColor: "var(--border)" }}>
                    <th className="pb-3 font-medium">Status</th>
                    <th className="pb-3 font-medium">Model</th>
                    <th className="pb-3 font-medium">Input</th>
                    <th className="pb-3 font-medium">Latency</th>
                    <th className="pb-3 font-medium">Time</th>
                  </tr>
                </thead>
                <tbody className="divide-y" style={{ borderColor: "var(--border)" }}>
                  {data.recent_executions.map((exec) => (
                    <tr key={exec.id} className="hover:bg-zinc-800/50">
                      <td className="py-3"><StatusBadge status={exec.status} /></td>
                      <td className="py-3 text-zinc-300 font-mono text-xs">{exec.model_name}</td>
                      <td className="py-3 text-zinc-300 max-w-xs truncate" title={exec.input_message}>{exec.input_message}</td>
                      <td className="py-3 text-zinc-400 font-mono text-xs">{exec.execution_time_ms ? `${exec.execution_time_ms}ms` : "—"}</td>
                      <td className="py-3 text-zinc-500 text-xs">{new Date(exec.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
