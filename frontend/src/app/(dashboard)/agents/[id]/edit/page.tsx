"use client";

import { useAuth } from "@/lib/auth";
import { useQuery, useMutation, useQueryClient } from "@tanstack/react-query";
import { agents as agentsApi, ApiError, type Agent } from "@/lib/api";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select } from "@/components/ui/select";
import { Card, CardHeader, CardTitle, CardContent, CardFooter } from "@/components/ui/card";
import { Breadcrumbs } from "@/components/ui/breadcrumbs";
import { Skeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";

function EditAgentForm({ agent, orgId, agentId }: { agent: Agent; orgId: string; agentId: string }) {
  const router = useRouter();
  const qc = useQueryClient();
  const toast = useToast();
  const [error, setError] = useState("");
  const [form, setForm] = useState({
    name: agent.name,
    description: agent.description || "",
    system_prompt: agent.system_prompt,
    model_name: agent.model_name,
    temperature: agent.temperature,
    max_tokens: agent.max_tokens,
    max_steps: agent.max_steps,
    tools: agent.tools || [],
  });

  const updateMut = useMutation({
    mutationFn: () => agentsApi.update(orgId, agentId, form),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["agent", orgId, agentId] });
      toast.success("Agent updated", "Configuration saved successfully.");
      router.push(`/agents/${agentId}`);
    },
    onError: (err: Error) => {
      const msg = err instanceof ApiError ? err.message : "Update failed";
      setError(msg);
      toast.error("Failed to update agent", msg);
    },
  });

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        updateMut.mutate();
      }}
      className="space-y-6"
    >
      {error && (
        <div className="p-3.5 rounded-xl bg-destructive/10 border border-destructive/20 text-destructive text-xs font-medium">
          {error}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Basic Details</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <Input
            label="Agent Name *"
            value={form.name}
            onChange={(e) => setForm((f) => ({ ...f, name: e.target.value }))}
            required
          />
          <Input
            label="Description"
            value={form.description}
            onChange={(e) => setForm((f) => ({ ...f, description: e.target.value }))}
            placeholder="Brief overview of agent capabilities"
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>System Instructions</CardTitle>
        </CardHeader>
        <CardContent>
          <Textarea
            label="System Prompt"
            value={form.system_prompt}
            onChange={(e) => setForm((f) => ({ ...f, system_prompt: e.target.value }))}
            rows={8}
            isCode
          />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Model Hyperparameters</CardTitle>
        </CardHeader>
        <CardContent className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <Select
            label="Foundation Model"
            value={form.model_name}
            onChange={(e) => setForm((f) => ({ ...f, model_name: e.target.value }))}
            options={[
              { value: "gemini-3.6-flash", label: "Gemini 3.6 Flash (Primary - Recommended)" },
              { value: "gemini-3.5-flash-lite", label: "Gemini 3.5 Flash-Lite (Fast / Cost Effective)" },
              { value: "gemini-3.5-flash", label: "Gemini 3.5 Flash (Fallback)" },
            ]}
          />
          <div className="space-y-1.5">
            <label className="block text-xs font-medium text-foreground">
              Temperature: {form.temperature}
            </label>
            <input
              type="range"
              min="0"
              max="2"
              step="0.1"
              value={form.temperature}
              onChange={(e) => setForm((f) => ({ ...f, temperature: parseFloat(e.target.value) }))}
              className="w-full accent-indigo-500 mt-2 cursor-pointer"
            />
          </div>
        </CardContent>
        <CardFooter className="flex flex-col-reverse sm:flex-row items-stretch sm:items-center gap-2.5 sm:gap-3">
          <Button type="button" variant="outline" onClick={() => router.back()} className="w-full sm:w-auto">
            Cancel
          </Button>
          <Button type="submit" isLoading={updateMut.isPending} className="w-full sm:w-auto">
            Save Changes
          </Button>
        </CardFooter>
      </Card>
    </form>
  );
}

export default function EditAgentPage() {
  const { currentOrg } = useAuth();
  const { id } = useParams<{ id: string }>();

  const { data: agent, isLoading } = useQuery({
    queryKey: ["agent", currentOrg?.id, id],
    queryFn: () => agentsApi.get(currentOrg!.id, id),
    enabled: !!currentOrg && !!id,
  });

  return (
    <div className="max-w-3xl space-y-6">
      <Breadcrumbs
        items={[
          { label: "Agents", href: "/agents" },
          { label: agent?.name || "Agent", href: `/agents/${id}` },
          { label: "Edit Configuration" },
        ]}
      />

      <div>
        <h1 className="text-xl font-bold tracking-tight text-foreground">Edit Agent Configuration</h1>
        <p className="text-xs text-muted-foreground mt-0.5">
          Update instructions, model parameters, and runtime tools.
        </p>
      </div>

      {isLoading ? (
        <div className="space-y-4">
          <Skeleton variant="card" />
          <Skeleton variant="card" />
        </div>
      ) : agent && currentOrg ? (
        <EditAgentForm key={agent.id} agent={agent} orgId={currentOrg.id} agentId={id} />
      ) : (
        <div className="text-center py-12 text-xs text-muted-foreground">
          Agent not found or organization access denied.
        </div>
      )}
    </div>
  );
}
