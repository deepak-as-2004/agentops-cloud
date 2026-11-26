"use client";
import { useAuth } from "@/lib/auth";
import { useQuery } from "@tanstack/react-query";
import { executions as execApi } from "@/lib/api";
import { useState } from "react";

function StatusBadge({ status, errorCategory }: { status: string; errorCategory?: string | null }) {
  const c: Record<string, string> = {
    completed: "bg-green-500/10 text-green-400 border-green-500/20",
    failed: "bg-red-500/10 text-red-400 border-red-500/20",
    running: "bg-blue-500/10 text-blue-400 border-blue-500/20",
    queued: "bg-yellow-500/10 text-yellow-400 border-yellow-500/20",
  };
  return (
    <div className="flex flex-col gap-1 items-start">
      <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${c[status] || "bg-zinc-800 text-zinc-400 border-zinc-700"}`}>
        {status}
      </span>
      {status === "failed" && errorCategory && (
        <span className="text-[10px] px-1.5 py-0.5 rounded bg-red-950/60 text-red-300 border border-red-800/40 font-mono">
          {errorCategory}
        </span>
      )}
    </div>
  );
}

export default function MonitoringPage() {
  const { currentOrg } = useAuth();
  const [selectedExec, setSelectedExec] = useState<string | null>(null);

  const { data: execs, isLoading } = useQuery({
    queryKey: ["executions", currentOrg?.id],
    queryFn: () => execApi.list(currentOrg!.id, { limit: 100 }),
    enabled: !!currentOrg,
    refetchInterval: 10000,
  });

  return (
    <div>
      <div className="mb-6">
        <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">Monitoring</h1>
        <p className="text-zinc-400 text-xs sm:text-sm mt-1">Real-time agent execution performance and reliability metrics</p>
      </div>

      <div className="rounded-xl overflow-hidden" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <div className="p-4 border-b flex justify-between items-center" style={{ borderColor: "var(--border)" }}>
          <h2 className="font-semibold text-white text-base sm:text-lg">Execution History</h2>
          <span className="text-xs text-zinc-500">{execs?.length || 0} total runs</span>
        </div>
        {isLoading ? (
          <div className="p-4 space-y-3">{[1, 2, 3].map(i => <div key={i} className="h-12 bg-zinc-800 rounded animate-pulse" />)}</div>
        ) : !execs?.length ? (
          <div className="p-8 text-center text-zinc-500 text-xs sm:text-sm">No executions recorded yet.</div>
        ) : (
          <div className="overflow-x-auto -mx-4 sm:mx-0 px-4 sm:px-0">
            <table className="w-full text-xs sm:text-sm min-w-[720px]">
              <thead>
                <tr className="text-zinc-400 text-left border-b" style={{ borderColor: "var(--border)" }}>
                  <th className="px-4 py-3 font-medium">Status & Error</th>
                  <th className="px-4 py-3 font-medium">Model</th>
                  <th className="px-4 py-3 font-medium">Input Query</th>
                  <th className="px-4 py-3 font-medium">Latency</th>
                  <th className="px-4 py-3 font-medium">Tokens</th>
                  <th className="px-4 py-3 font-medium">Cost</th>
                  <th className="px-4 py-3 font-medium">Timestamp</th>
                </tr>
              </thead>
              <tbody>
                {execs.map((exec) => (
                  <tr
                    key={exec.id}
                    onClick={() => setSelectedExec(selectedExec === exec.id ? null : exec.id)}
                    className="border-b hover:bg-zinc-800/30 cursor-pointer transition-colors"
                    style={{ borderColor: "var(--border)" }}
                  >
                    <td className="px-4 py-3">
                      <StatusBadge status={exec.status} errorCategory={exec.error_category} />
                    </td>
                    <td className="px-4 py-3 text-zinc-300 font-mono text-xs">{exec.model_name}</td>
                    <td className="px-4 py-3 text-zinc-300 max-w-xs truncate" title={exec.input_message}>
                      {exec.input_message}
                    </td>
                    <td className="px-4 py-3 text-zinc-400 font-mono text-xs">
                      {exec.execution_time_ms ? `${exec.execution_time_ms.toLocaleString()}ms` : "—"}
                    </td>
                    <td className="px-4 py-3 text-zinc-400 font-mono text-xs">
                      {exec.token_usage
                        ? `${(exec.token_usage.input_tokens + exec.token_usage.output_tokens).toLocaleString()}`
                        : "—"}
                    </td>
                    <td className="px-4 py-3 text-zinc-400 font-mono text-xs">
                      {exec.estimated_cost != null ? `$${exec.estimated_cost.toFixed(6)}` : "Unknown"}
                    </td>
                    <td className="px-4 py-3 text-zinc-500 text-xs font-mono">
                      {new Date(exec.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' })}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
