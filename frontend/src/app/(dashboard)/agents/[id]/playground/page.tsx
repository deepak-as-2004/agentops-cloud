"use client";
import { useAuth } from "@/lib/auth";
import { useQuery, useMutation } from "@tanstack/react-query";
import { agents as agentsApi, executions as execApi, type ExecutionDetail } from "@/lib/api";
import { useParams } from "next/navigation";
import { useState, useRef, useEffect } from "react";

interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
  execution?: ExecutionDetail;
  error?: string;
  loading?: boolean;
}

export default function PlaygroundPage() {
  const { currentOrg } = useAuth();
  const { id } = useParams<{ id: string }>();
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [expandedSteps, setExpandedSteps] = useState<Set<string>>(new Set());
  const scrollRef = useRef<HTMLDivElement>(null);

  const { data: agent } = useQuery({
    queryKey: ["agent", currentOrg?.id, id],
    queryFn: () => agentsApi.get(currentOrg!.id, id),
    enabled: !!currentOrg && !!id,
  });

  const executeMut = useMutation({
    mutationFn: async (message: string) => {
      const result = await agentsApi.execute(currentOrg!.id, id, message);
      // Fetch full execution detail with steps
      const detail = await execApi.get(currentOrg!.id, result.id);
      return detail;
    },
    onMutate: (message) => {
      setMessages((prev) => [
        ...prev,
        { role: "user", content: message },
        { role: "assistant", content: "", loading: true },
      ]);
    },
    onSuccess: (detail) => {
      setMessages((prev) => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          role: "assistant",
          content: detail.output_message || "No response generated.",
          execution: detail as ExecutionDetail,
        };
        return updated;
      });
    },
    onError: (error: Error) => {
      setMessages((prev) => {
        const updated = [...prev];
        updated[updated.length - 1] = {
          role: "assistant",
          content: "",
          error: error.message || "Execution failed",
        };
        return updated;
      });
    },
  });

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages]);

  const handleSend = () => {
    const msg = input.trim();
    if (!msg || executeMut.isPending) return;
    setInput("");
    executeMut.mutate(msg);
  };

  const toggleStep = (stepId: string) => {
    setExpandedSteps((prev) => {
      const next = new Set(prev);
      if (next.has(stepId)) {
        next.delete(stepId);
      } else {
        next.add(stepId);
      }
      return next;
    });
  };

  return (
    <div className="flex flex-col h-[calc(100dvh-7.5rem)] sm:h-[calc(100vh-7rem)]">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 mb-4">
        <div>
          <h1 className="text-lg sm:text-xl font-bold text-white tracking-tight">{agent?.name || "Agent"} Playground</h1>
          <p className="text-xs sm:text-sm text-zinc-400">Test your agent interactively</p>
        </div>
        <div className="flex items-center gap-2 text-xs text-zinc-500 self-start sm:self-auto">
          <span className="px-2 py-1 rounded bg-zinc-800 font-mono text-[11px]">{agent?.model_name}</span>
          <span className="px-2 py-1 rounded bg-zinc-800">T: {agent?.temperature}</span>
        </div>
      </div>

      {/* Chat Area */}
      <div ref={scrollRef} className="flex-1 overflow-auto rounded-xl p-3 sm:p-4 space-y-4" style={{ background: "var(--card)", border: "1px solid var(--border)" }}>
        {messages.length === 0 && (
          <div className="text-center py-12 sm:py-16">
            <svg className="w-10 sm:w-12 h-10 sm:h-12 mx-auto mb-4 text-zinc-600" fill="none" viewBox="0 0 24 24" strokeWidth={1} stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" d="M8.625 12a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H8.25m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0H12m4.125 0a.375.375 0 11-.75 0 .375.375 0 01.75 0zm0 0h-.375M21 12c0 4.556-4.03 8.25-9 8.25a9.764 9.764 0 01-2.555-.337A5.972 5.972 0 015.41 20.97a5.969 5.969 0 01-.474-.065 4.48 4.48 0 00.978-2.025c.09-.457-.133-.901-.467-1.226C3.93 16.178 3 14.189 3 12c0-4.556 4.03-8.25 9-8.25s9 3.694 9 8.25z" />
            </svg>
            <p className="text-zinc-400 text-xs sm:text-sm">Send a message to start testing</p>
            <div className="mt-4 flex flex-wrap gap-2 justify-center max-w-full">
              {["What's the status of TKT-001?", "List all open tickets", "Search the knowledge base for VPN policy"].map((s) => (
                <button key={s} onClick={() => { setInput(s); }} className="px-3 py-1.5 rounded-lg text-xs text-zinc-300 hover:text-white transition-colors cursor-pointer max-w-full truncate" style={{ background: "var(--secondary)" }}>
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}

        {messages.map((msg, i) => (
          <div key={i} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
            <div className={`max-w-[92%] sm:max-w-[80%] ${msg.role === "user" ? "" : "w-full"}`}>
              {/* Message bubble */}
              <div className={`rounded-xl px-3.5 sm:px-4 py-2.5 sm:py-3 ${
                msg.role === "user"
                  ? "bg-indigo-600 text-white"
                  : "bg-zinc-800/50"
              }`}>
                {msg.loading ? (
                  <div className="flex items-center gap-2 text-zinc-400">
                    <div className="w-4 h-4 border-2 border-indigo-500 border-t-transparent rounded-full animate-spin" />
                    <span className="text-sm">Thinking...</span>
                  </div>
                ) : msg.error ? (
                  <div className="text-red-400 text-xs sm:text-sm">⚠ {msg.error}</div>
                ) : (
                  <p className="text-xs sm:text-sm whitespace-pre-wrap">{msg.content}</p>
                )}
              </div>

              {/* Execution details */}
              {msg.execution && (
                <div className="mt-2 space-y-1">
                  {/* Metadata */}
                  <div className="flex flex-wrap gap-2 text-xs text-zinc-500">
                    <span className="font-mono">{msg.execution.execution_time_ms}ms</span>
                    {msg.execution.token_usage && (
                      <span className="font-mono">{msg.execution.token_usage.input_tokens + msg.execution.token_usage.output_tokens} tokens</span>
                    )}
                    {msg.execution.estimated_cost != null && (
                      <span className="font-mono">${msg.execution.estimated_cost.toFixed(6)}</span>
                    )}
                  </div>

                  {/* Tool calls */}
                  {msg.execution.steps?.filter((s) => s.step_type === "tool_call").map((step) => (
                    <div key={step.id} className="rounded-lg overflow-hidden" style={{ border: "1px solid var(--border)" }}>
                      <button
                        onClick={() => toggleStep(step.id)}
                        className="w-full flex items-center justify-between px-3 py-2 text-xs hover:bg-zinc-800/50 cursor-pointer"
                      >
                        <span className="flex items-center gap-2 truncate">
                          <span className="w-1.5 h-1.5 rounded-full bg-blue-400 shrink-0" />
                          <span className="text-blue-400 font-medium truncate">🔧 {step.tool_name}</span>
                        </span>
                        <span className="text-zinc-500 shrink-0">{expandedSteps.has(step.id) ? "▼" : "▶"}</span>
                      </button>
                      {expandedSteps.has(step.id) && (
                        <div className="px-3 py-2 bg-zinc-900 text-xs space-y-2 border-t overflow-x-auto" style={{ borderColor: "var(--border)" }}>
                          {step.tool_input && (
                            <div>
                              <span className="text-zinc-500">Input:</span>
                              <pre className="text-zinc-300 mt-1 font-mono text-[11px] overflow-x-auto">{JSON.stringify(step.tool_input, null, 2)}</pre>
                            </div>
                          )}
                          {step.tool_output && (
                            <div>
                              <span className="text-zinc-500">Output:</span>
                              <pre className="text-zinc-300 mt-1 font-mono text-[11px] whitespace-pre-wrap overflow-x-auto">{step.tool_output}</pre>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        ))}
      </div>

      {/* Input */}
      <div className="mt-3 flex gap-2 items-center">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && !e.shiftKey && handleSend()}
          placeholder="Type a message..."
          disabled={executeMut.isPending}
          className="flex-1 min-w-0 px-3.5 sm:px-4 py-2.5 sm:py-3 rounded-xl text-xs sm:text-sm bg-zinc-900 border border-zinc-700 text-white placeholder-zinc-500 focus:outline-none focus:ring-2 focus:ring-indigo-500 disabled:opacity-50"
        />
        <button
          onClick={handleSend}
          disabled={executeMut.isPending || !input.trim()}
          className="px-4 sm:px-6 py-2.5 sm:py-3 rounded-xl bg-indigo-600 hover:bg-indigo-500 text-white text-xs sm:text-sm font-medium transition-colors disabled:opacity-50 shrink-0 cursor-pointer"
        >
          Send
        </button>
      </div>
    </div>
  );
}
