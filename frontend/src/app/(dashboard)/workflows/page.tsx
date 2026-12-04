"use client";
import { useAuth } from "@/lib/auth";
import { useQuery } from "@tanstack/react-query";
import { workflows as wfApi } from "@/lib/api";
import Link from "next/link";

export default function WorkflowsPage() {
  const { currentOrg } = useAuth();
  const { data: wfList, isLoading } = useQuery({
    queryKey: ["workflows", currentOrg?.id],
    queryFn: () => wfApi.list(currentOrg!.id),
    enabled: !!currentOrg,
  });

  return (
    <div>
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-6">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">Workflows</h1>
          <p className="text-zinc-400 text-xs sm:text-sm mt-1">Automate multi-step processes</p>
        </div>
        <Link
          href="/workflows/new"
          className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium transition-colors text-center w-full sm:w-auto"
        >
          + Create Workflow
        </Link>
      </div>

      {isLoading ? (
        <div className="space-y-3">
          {[1, 2].map((i) => (
            <div key={i} className="rounded-xl p-4 sm:p-5 animate-pulse" style={{ background: "var(--card)" }}>
              <div className="h-5 bg-zinc-800 rounded w-1/3 mb-2" />
              <div className="h-4 bg-zinc-800 rounded w-2/3" />
            </div>
          ))}
        </div>
      ) : !wfList?.length ? (
        <div className="text-center py-16 rounded-xl" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <p className="text-zinc-500 text-xs sm:text-sm mb-4">No workflows yet.</p>
          <Link href="/workflows/new" className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium">
            Create Workflow
          </Link>
        </div>
      ) : (
        <div className="space-y-3">
          {wfList.map((wf) => (
            <Link
              key={wf.id}
              href={`/workflows/${wf.id}`}
              className="block rounded-xl p-4 sm:p-5 hover:border-indigo-500/50 transition-colors"
              style={{ background: "var(--card)", border: "1px solid var(--border)" }}
            >
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <h3 className="font-semibold text-white">{wf.name}</h3>
                  <p className="text-sm text-zinc-400 mt-1">{wf.description || "No description"}</p>
                </div>
                <div className="flex items-center gap-3 shrink-0">
                  <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${wf.status === "active" ? "bg-green-500/10 text-green-400 border-green-500/20" : "bg-zinc-800 text-zinc-400 border-zinc-700"}`}>
                    {wf.status}
                  </span>
                  <span className="text-xs text-zinc-500">{wf.definition?.nodes?.length || 0} nodes</span>
                </div>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
