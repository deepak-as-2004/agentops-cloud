"use client";
import { useAuth } from "@/lib/auth";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { orgs, ApiError } from "@/lib/api";
import { useState } from "react";

export default function SettingsPage() {
  const { currentOrg, user } = useAuth();
  const qc = useQueryClient();
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState("viewer");
  const [inviteError, setInviteError] = useState("");
  const [inviteSuccess, setInviteSuccess] = useState("");

  const { data: members } = useQuery({
    queryKey: ["members", currentOrg?.id],
    queryFn: () => orgs.members(currentOrg!.id),
    enabled: !!currentOrg,
  });

  const inviteMut = useMutation({
    mutationFn: () => orgs.invite(currentOrg!.id, { email: inviteEmail, role: inviteRole }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["members"] });
      setInviteEmail(""); setInviteSuccess("Member invited!"); setInviteError("");
    },
    onError: (err: Error) => { setInviteError(err instanceof ApiError ? err.message : "Invite failed"); setInviteSuccess(""); },
  });

  const removeMut = useMutation({
    mutationFn: (userId: string) => orgs.removeMember(currentOrg!.id, userId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["members"] }),
  });

  const roleColors: Record<string, string> = {
    owner: "bg-purple-500/10 text-purple-400 border-purple-500/20",
    admin: "bg-blue-500/10 text-blue-400 border-blue-500/20",
    developer: "bg-green-500/10 text-green-400 border-green-500/20",
    viewer: "bg-zinc-700/30 text-zinc-400 border-zinc-600",
  };

  return (
    <div className="max-w-3xl w-full">
      <h1 className="text-xl sm:text-2xl font-bold text-white mb-6 tracking-tight">Settings</h1>

      {/* Organization */}
      <div className="rounded-xl p-4 sm:p-5 mb-6" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <h2 className="font-semibold text-white mb-4">Organization</h2>
        <dl className="space-y-3 text-sm">
          <div className="flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-2"><dt className="text-zinc-400">Name</dt><dd className="text-white">{currentOrg?.name}</dd></div>
          <div className="flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-2"><dt className="text-zinc-400">Slug</dt><dd className="text-zinc-300 font-mono text-xs">{currentOrg?.slug}</dd></div>
          <div className="flex flex-col sm:flex-row sm:justify-between gap-1 sm:gap-2"><dt className="text-zinc-400">ID</dt><dd className="text-zinc-500 font-mono text-xs break-all">{currentOrg?.id}</dd></div>
        </dl>
      </div>

      {/* Members */}
      <div className="rounded-xl p-4 sm:p-5 mb-6" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <h2 className="font-semibold text-white mb-4">Members</h2>

        {/* Invite */}
        <div className="flex flex-col sm:flex-row gap-2 mb-4">
          <input
            value={inviteEmail}
            onChange={(e) => setInviteEmail(e.target.value)}
            placeholder="user@email.com"
            className="flex-1 px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white focus:outline-none focus:ring-1 focus:ring-indigo-500"
          />
          <select
            value={inviteRole}
            onChange={(e) => setInviteRole(e.target.value)}
            className="px-3 py-2 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white cursor-pointer"
          >
            <option value="viewer">Viewer</option>
            <option value="developer">Developer</option>
            <option value="admin">Admin</option>
          </select>
          <button
            onClick={() => inviteMut.mutate()}
            disabled={!inviteEmail || inviteMut.isPending}
            className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50 transition-colors cursor-pointer w-full sm:w-auto"
          >
            Invite
          </button>
        </div>
        {inviteError && <p className="text-red-400 text-sm mb-3">{inviteError}</p>}
        {inviteSuccess && <p className="text-green-400 text-sm mb-3">{inviteSuccess}</p>}

        {/* Member list */}
        <div className="space-y-2">
          {members?.map((m) => (
            <div key={m.id} className="flex flex-col sm:flex-row sm:items-center justify-between gap-2.5 p-3 rounded-lg hover:bg-zinc-800/50 transition-colors">
              <div className="flex items-center gap-3">
                <div className="w-8 h-8 rounded-full bg-indigo-600 flex items-center justify-center text-white text-sm font-medium shrink-0">
                  {m.full_name?.charAt(0) || "?"}
                </div>
                <div className="min-w-0">
                  <p className="text-sm text-white truncate">{m.full_name}</p>
                  <p className="text-xs text-zinc-500 truncate">{m.email}</p>
                </div>
              </div>
              <div className="flex items-center gap-2 self-end sm:self-auto">
                <span className={`px-2 py-0.5 rounded-full text-xs font-medium border ${roleColors[m.role] || roleColors.viewer}`}>{m.role}</span>
                {m.role !== "owner" && m.user_id !== user?.id && (
                  <button onClick={() => removeMut.mutate(m.user_id)} className="text-zinc-500 hover:text-red-400 text-xs cursor-pointer">Remove</button>
                )}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* API Info */}
      <div className="rounded-xl p-4 sm:p-5" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <h2 className="font-semibold text-white mb-3">API Access</h2>
        <p className="text-xs sm:text-sm text-zinc-400 mb-2">Base URL for API access:</p>
        <code className="block p-3 rounded-lg bg-zinc-900 text-xs sm:text-sm text-green-400 font-mono overflow-x-auto break-all">
          http://localhost:8000/api/orgs/{currentOrg?.id}
        </code>
      </div>
    </div>
  );
}
