"use client";
import { useAuth } from "@/lib/auth";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { knowledge as kbApi, ApiError } from "@/lib/api";
import { useState, useRef } from "react";

export default function KnowledgePage() {
  const { currentOrg } = useAuth();
  const qc = useQueryClient();
  const fileRef = useRef<HTMLInputElement>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<Awaited<ReturnType<typeof kbApi.search>> | null>(null);
  const [uploading, setUploading] = useState(false);

  const { data: docs, isLoading } = useQuery({
    queryKey: ["knowledge-docs", currentOrg?.id],
    queryFn: () => kbApi.list(currentOrg!.id),
    enabled: !!currentOrg,
  });

  const uploadMut = useMutation({
    mutationFn: (file: File) => kbApi.upload(currentOrg!.id, file),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["knowledge-docs"] }); setUploading(false); },
    onError: () => setUploading(false),
  });

  const deleteMut = useMutation({
    mutationFn: (docId: string) => kbApi.delete(currentOrg!.id, docId),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["knowledge-docs"] }),
  });

  const handleSearch = async () => {
    if (!currentOrg || !searchQuery.trim()) return;
    try {
      const results = await kbApi.search(currentOrg.id, searchQuery);
      setSearchResults(results);
    } catch { setSearchResults([]); }
  };

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) { setUploading(true); uploadMut.mutate(file); }
  };

  return (
    <div>
      <div className="flex items-center justify-between mb-6">
        <div><h1 className="text-2xl font-bold text-white">Knowledge Base</h1><p className="text-zinc-400 mt-1">Upload and search organization documents</p></div>
        <button onClick={() => fileRef.current?.click()} disabled={uploading} className="px-4 py-2 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium disabled:opacity-50">
          {uploading ? "Uploading..." : "📄 Upload Document"}
        </button>
        <input ref={fileRef} type="file" accept=".txt,.md,.csv,.json" onChange={handleFileChange} className="hidden" />
      </div>

      {/* Search */}
      <div className="mb-6 flex gap-2">
        <input value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} onKeyDown={(e) => e.key === "Enter" && handleSearch()} placeholder="Search knowledge base..." className="flex-1 px-4 py-2.5 rounded-lg text-sm bg-zinc-900 border border-zinc-700 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500" />
        <button onClick={handleSearch} className="px-4 py-2.5 rounded-lg bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-medium">Search</button>
      </div>

      {/* Search Results */}
      {searchResults && (
        <div className="mb-6 rounded-xl p-5 space-y-3" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
          <h2 className="font-semibold text-white">Search Results ({searchResults.length})</h2>
          {!searchResults.length ? (
            <p className="text-zinc-500 text-sm">No results found for &quot;{searchQuery}&quot;</p>
          ) : searchResults.map((r, i) => (
            <div key={i} className="p-3 rounded-lg bg-zinc-800/50 border border-zinc-700">
              <div className="flex items-center gap-2 mb-2">
                <span className="text-xs text-indigo-400 font-medium">📄 {r.document_filename}</span>
                <span className="text-xs text-zinc-500">Chunk {r.chunk_index}</span>
              </div>
              <p className="text-sm text-zinc-300">{r.chunk_content}</p>
            </div>
          ))}
        </div>
      )}

      {/* Documents */}
      <div className="rounded-xl" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        <div className="p-4 border-b" style={{ borderColor: "var(--border)" }}>
          <h2 className="font-semibold text-white">Documents</h2>
        </div>
        <div className="p-4">
          {isLoading ? (
            <div className="space-y-3">{[1,2].map(i => <div key={i} className="h-14 bg-zinc-800 rounded-lg animate-pulse"/>)}</div>
          ) : !docs?.length ? (
            <p className="text-center text-zinc-500 py-8">No documents uploaded yet. Upload .txt, .md, .csv, or .json files.</p>
          ) : (
            <div className="space-y-2">
              {docs.map((doc) => (
                <div key={doc.id} className="flex items-center justify-between p-3 rounded-lg hover:bg-zinc-800/50">
                  <div className="flex items-center gap-3">
                    <span className="text-lg">📄</span>
                    <div>
                      <p className="text-sm text-white font-medium">{doc.filename}</p>
                      <p className="text-xs text-zinc-500">{doc.chunk_count} chunks · {doc.file_size ? `${(doc.file_size / 1024).toFixed(1)} KB` : "—"} · {doc.status}</p>
                    </div>
                  </div>
                  <button onClick={() => deleteMut.mutate(doc.id)} className="text-zinc-500 hover:text-red-400 text-sm">Delete</button>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
