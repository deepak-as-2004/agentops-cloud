"use client";

import React, { useState } from "react";
import { Logo } from "@/components/brand/logo";
import { Button } from "@/components/ui/button";
import { Badge, StatusBadge } from "@/components/ui/badge";
import { Card } from "@/components/ui/card";
import { Input, SearchInput, PasswordInput } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { Select } from "@/components/ui/select";
import { Tabs, TabsList, TabTrigger, TabContent } from "@/components/ui/tabs";
import { Dialog, ConfirmDialog } from "@/components/ui/dialog";
import { Drawer } from "@/components/ui/drawer";
import { Skeleton, TableRowSkeleton } from "@/components/ui/skeleton";
import { useToast } from "@/components/ui/toast";
import { EmptyState } from "@/components/ui/empty-state";
import { Breadcrumbs } from "@/components/ui/breadcrumbs";
import { StatCard } from "@/components/ui/stat-card";
import { DataTable } from "@/components/ui/data-table";
import { ThemeToggle } from "@/components/ui/theme-toggle";
import {
  Activity,
  Bot,
  Zap,
  Play,
  ArrowRight,
  Database,
  Layers,
  Inbox,
} from "lucide-react";

export default function DesignSystemGalleryPage() {
  const toast = useToast();
  const [searchValue, setSearchValue] = useState("");
  const [isDialogOpen, setIsDialogOpen] = useState(false);
  const [isConfirmOpen, setIsConfirmOpen] = useState(false);
  const [isDrawerOpen, setIsDrawerOpen] = useState(false);

  const sampleTableData = [
    {
      id: "exec_01",
      agent: "IT Support Agent",
      status: "completed",
      model: "gemini-3.6-flash",
      latency: "412ms",
      tokens: "1,248",
      cost: "$0.0004",
      time: "2m ago",
    },
    {
      id: "exec_02",
      agent: "Jira Triage Assistant",
      status: "running",
      model: "gemini-3.6-flash",
      latency: "—",
      tokens: "—",
      cost: "—",
      time: "just now",
    },
    {
      id: "exec_03",
      agent: "Security Policy Validator",
      status: "failed",
      errorCategory: "RateLimitExceeded",
      model: "gemini-3.5-flash-lite",
      latency: "1,890ms",
      tokens: "856",
      cost: "$0.0001",
      time: "14m ago",
    },
    {
      id: "exec_04",
      agent: "Knowledge Vector Extractor",
      status: "paused",
      model: "gemini-3.5-flash",
      latency: "620ms",
      tokens: "2,410",
      cost: "$0.0008",
      time: "1h ago",
    },
  ];

  return (
    <div className="min-h-screen bg-background text-foreground p-4 sm:p-6 md:p-12 space-y-12 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-6 border-b border-border">
        <div>
          <div className="flex items-center gap-3">
            <Logo size="lg" showBadge badgeText="Design System" />
          </div>
          <p className="text-xs text-muted-foreground mt-2 max-w-xl">
            Enterprise design tokens, typography, and reusable component library engineered for AgentOps Cloud.
            Strictly neutral slate/zinc aesthetics with subtle indigo accents and accessible contrast.
          </p>
        </div>
        <div className="flex items-center gap-3">
          <ThemeToggle variant="segmented" />
          <ThemeToggle variant="icon" />
          <Button size="sm" leftIcon={<Play className="w-3.5 h-3.5" />} onClick={() => setIsDrawerOpen(true)}>
            Open Trace Drawer
          </Button>
        </div>
      </div>

      {/* Breadcrumbs Preview */}
      <section className="space-y-3">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Breadcrumbs Navigation</h2>
        <Breadcrumbs
          items={[
            { label: "Organizations", href: "#" },
            { label: "Acme Corp", href: "#" },
            { label: "Agents", href: "#" },
            { label: "IT Support Triage Agent" },
          ]}
        />
      </section>

      {/* Branding & Logo Treatment */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Brand Identity & Logo Marks</h2>
        <Card className="p-6">
          <div className="flex flex-wrap items-center gap-8">
            <Logo size="sm" showBadge badgeText="v2.0" />
            <Logo size="md" showBadge badgeText="Enterprise" />
            <Logo size="lg" showBadge badgeText="Production" />
            <Logo size="md" showWordmark={false} />
          </div>
        </Card>
      </section>

      {/* Buttons */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Button Variants & Sizes</h2>
        <Card className="p-6 space-y-6">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="default">Default Primary</Button>
            <Button variant="secondary">Secondary</Button>
            <Button variant="outline">Outline</Button>
            <Button variant="ghost">Ghost Action</Button>
            <Button variant="destructive">Destructive</Button>
            <Button variant="link">Inline Link</Button>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-border/60">
            <Button size="xs" variant="outline">Size XS</Button>
            <Button size="sm" variant="default" leftIcon={<Bot className="w-3.5 h-3.5" />}>Size SM with Icon</Button>
            <Button size="md" variant="secondary" rightIcon={<ArrowRight className="w-4 h-4" />}>Size MD with Icon</Button>
            <Button size="lg" variant="default">Size LG Action</Button>
            <Button size="icon" variant="outline"><Activity className="w-4 h-4" /></Button>
            <Button size="sm" isLoading>Loading State</Button>
            <Button size="sm" disabled>Disabled</Button>
          </div>
        </Card>
      </section>

      {/* Badges & Status Signals */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Status Badges & Metrics Chips</h2>
        <Card className="p-6">
          <div className="flex flex-wrap items-center gap-3">
            <StatusBadge status="completed" />
            <StatusBadge status="active" />
            <StatusBadge status="running" />
            <StatusBadge status="queued" />
            <StatusBadge status="paused" />
            <StatusBadge status="draft" />
            <StatusBadge status="failed" errorCategory="LLMTimeoutError" />
            <Badge variant="info" withDot>Telemetry Syncing</Badge>
            <Badge variant="outline">gemini-3.6-flash</Badge>
          </div>
        </Card>
      </section>

      {/* Stat Cards */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">KPI Observability Stat Cards</h2>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard
            label="Total Executions"
            value="148,290"
            subValue="last 30 days"
            trend={{ value: 14.8, direction: "up", label: "vs prev week" }}
            icon={<Activity className="w-4 h-4" />}
          />
          <StatCard
            label="Avg Latency (p95)"
            value="438ms"
            subValue="target < 600ms"
            trend={{ value: 6.2, direction: "down", label: "faster response" }}
            icon={<Zap className="w-4 h-4" />}
          />
          <StatCard
            label="Active Agent Fleet"
            value="38"
            subValue="out of 42 deployed"
            trend={{ value: 0, direction: "neutral", label: "no churn" }}
            icon={<Bot className="w-4 h-4" />}
          />
          <StatCard
            label="Estimated Spend"
            value="$42.18"
            subValue="budget: $150.00"
            trend={{ value: 3.1, direction: "up", label: "within threshold" }}
            icon={<Database className="w-4 h-4" />}
          />
        </div>
      </section>

      {/* Form Controls */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Form Inputs & Select Controls</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6 space-y-4">
            <Input label="Agent Name" placeholder="e.g. IT Helpdesk Autonomous Agent" helperText="A unique identifier for your AI agent." />
            <SearchInput
              value={searchValue}
              onChange={(e) => setSearchValue(e.target.value)}
              onClear={() => setSearchValue("")}
              placeholder="Search knowledge documents, traces, models..."
            />
            <PasswordInput label="API Secret Key" placeholder="sk-antigravity-..." />
            <Input label="Validation Error Example" defaultValue="invalid-input" error="Invalid format: expected alphanumeric slug." />
          </Card>

          <Card className="p-6 space-y-4">
            <Select
              label="Foundation Model"
              options={[
                { value: "gemini-3.6-flash", label: "Gemini 3.6 Flash (Primary - Recommended)" },
                { value: "gemini-3.5-flash-lite", label: "Gemini 3.5 Flash-Lite (Fast / Cost Effective)" },
                { value: "gemini-3.5-flash", label: "Gemini 3.5 Flash (Fallback)" },
              ]}
              helperText="Determines reasoning capacity, context window, and per-token pricing."
            />
            <Textarea
              label="System Instructions"
              rows={4}
              isCode
              defaultValue="You are an enterprise AI agent deployed on AgentOps Cloud..."
              helperText="Supports Markdown and system persona directives."
            />
          </Card>
        </div>
      </section>

      {/* Tabs */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Tabs System</h2>
        <Card className="p-6">
          <Tabs defaultValue="overview">
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-4">
              <TabsList variant="underline">
                <TabTrigger value="overview" icon={<Layers className="w-3.5 h-3.5" />}>Overview</TabTrigger>
                <TabTrigger value="traces" icon={<Activity className="w-3.5 h-3.5" />}>Execution Traces</TabTrigger>
                <TabTrigger value="settings">Configuration</TabTrigger>
              </TabsList>
              <TabsList variant="pills">
                <TabTrigger value="overview" variant="pills">24 Hours</TabTrigger>
                <TabTrigger value="traces" variant="pills">7 Days</TabTrigger>
              </TabsList>
            </div>
            <TabContent value="overview" className="p-4 rounded-lg bg-secondary/30 text-xs text-muted-foreground">
              Overview Tab Content: Displays real-time agent metrics, latency distribution, and execution volume.
            </TabContent>
            <TabContent value="traces" className="p-4 rounded-lg bg-secondary/30 text-xs text-muted-foreground">
              Execution Traces Tab Content: Shows waterfall breakdown of model steps and tool invocations.
            </TabContent>
            <TabContent value="settings" className="p-4 rounded-lg bg-secondary/30 text-xs text-muted-foreground">
              Configuration Tab Content: Manage temperature, max tokens, and connected tool APIs.
            </TabContent>
          </Tabs>
        </Card>
      </section>

      {/* Data Table */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Data Table with Status Chips</h2>
        <DataTable
          columns={[
            {
              key: "status",
              header: "Status",
              render: (row) => <StatusBadge status={row.status} errorCategory={row.errorCategory} />,
            },
            {
              key: "agent",
              header: "Agent Name",
              render: (row) => <span className="font-semibold text-foreground">{row.agent}</span>,
            },
            {
              key: "model",
              header: "Model",
              render: (row) => <code className="text-[11px] font-mono text-muted-foreground">{row.model}</code>,
            },
            {
              key: "latency",
              header: "Latency",
              render: (row) => <span className="font-mono tabular-nums text-foreground">{row.latency}</span>,
            },
            {
              key: "tokens",
              header: "Tokens",
              render: (row) => <span className="font-mono tabular-nums text-muted-foreground">{row.tokens}</span>,
            },
            {
              key: "cost",
              header: "Est. Cost",
              render: (row) => <span className="font-mono tabular-nums text-muted-foreground">{row.cost}</span>,
            },
            {
              key: "time",
              header: "Executed",
              render: (row) => <span className="text-muted-foreground">{row.time}</span>,
            },
          ]}
          data={sampleTableData}
          keyExtractor={(row) => row.id}
          onRowClick={(row) => {
            toast.info("Selected Run", `Viewing execution ID: ${row.id}`);
            setIsDrawerOpen(true);
          }}
        />
      </section>

      {/* Toast, Dialogs & Modals */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Modals, Drawers & Toast Notifications</h2>
        <Card className="p-6">
          <div className="flex flex-wrap items-center gap-3">
            <Button
              variant="outline"
              size="sm"
              onClick={() => toast.success("Deployment Active", "Agent v1.4 successfully published to production.")}
            >
              Trigger Success Toast
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => toast.error("Deployment Failed", "API key quota exhausted on upstream Gemini endpoint.")}
            >
              Trigger Error Toast
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => toast.warning("Approaching Rate Limit", "85% of execution quota consumed this hour.")}
            >
              Trigger Warning Toast
            </Button>
            <Button variant="secondary" size="sm" onClick={() => setIsDialogOpen(true)}>
              Open Standard Dialog
            </Button>
            <Button variant="destructive" size="sm" onClick={() => setIsConfirmOpen(true)}>
              Open Destructive Dialog
            </Button>
          </div>
        </Card>
      </section>

      {/* Skeletons & Empty States */}
      <section className="space-y-4">
        <h2 className="text-sm font-semibold tracking-tight text-muted-foreground uppercase">Loading Skeletons & Empty States</h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6 space-y-4">
            <h3 className="text-xs font-semibold text-muted-foreground uppercase">Loading Skeleton Preview</h3>
            <div className="space-y-3">
              <Skeleton className="h-6 w-1/3" />
              <Skeleton className="h-4 w-full" />
              <Skeleton className="h-4 w-4/5" />
              <div className="overflow-hidden rounded-lg border border-border">
                <table className="w-full">
                  <tbody>
                    <TableRowSkeleton columns={3} />
                    <TableRowSkeleton columns={3} />
                  </tbody>
                </table>
              </div>
            </div>
          </Card>

          <EmptyState
            icon={<Inbox className="w-6 h-6" />}
            title="No Knowledge Documents Uploaded"
            description="Upload PDF, Markdown, or text documentation to enable RAG vector retrieval for your agents."
            actionLabel="Upload First Document"
            onAction={() => toast.info("Action Triggered", "Document upload dialog would open.")}
            secondaryActionLabel="Explore Templates"
            onSecondaryAction={() => toast.info("Templates", "Opening enterprise templates...")}
          />
        </div>
      </section>

      {/* Standard Dialog */}
      <Dialog
        isOpen={isDialogOpen}
        onClose={() => setIsDialogOpen(false)}
        title="Deploy AI Agent"
        description="Verify agent deployment settings before routing live traffic."
      >
        <div className="space-y-4 text-xs">
          <p className="text-muted-foreground leading-relaxed">
            Deploying <strong className="text-foreground">IT Support Agent (v1.2)</strong> to the active environment.
            Active requests will immediately route to the updated model configuration.
          </p>
          <div className="flex justify-end gap-2 pt-4 border-t border-border/60">
            <Button variant="outline" size="sm" onClick={() => setIsDialogOpen(false)}>
              Cancel
            </Button>
            <Button
              size="sm"
              onClick={() => {
                setIsDialogOpen(false);
                toast.success("Deployed", "Agent is now receiving production traffic.");
              }}
            >
              Confirm Deployment
            </Button>
          </div>
        </div>
      </Dialog>

      {/* Confirm Destructive Dialog */}
      <ConfirmDialog
        isOpen={isConfirmOpen}
        onClose={() => setIsConfirmOpen(false)}
        onConfirm={() => {
          setIsConfirmOpen(false);
          toast.error("Agent Deleted", "The selected agent and its versions have been deleted.");
        }}
        title="Delete AI Agent?"
        description="Are you sure you want to permanently delete this agent? All execution history and deployment snapshots associated with this agent will be removed. This action cannot be undone."
        confirmText="Delete Agent"
      />

      {/* Slide-Over Drawer */}
      <Drawer
        isOpen={isDrawerOpen}
        onClose={() => setIsDrawerOpen(false)}
        title="Execution Trace Waterfall"
        subtitle="Trace ID: exec_8f93a102 · Total Duration: 412ms"
        width="lg"
      >
        <div className="space-y-6 text-xs">
          {/* Metadata Grid */}
          <div className="grid grid-cols-2 gap-3 p-3.5 rounded-xl border border-border bg-secondary/30">
            <div>
              <span className="text-muted-foreground block text-[11px]">Model</span>
              <span className="font-mono text-foreground font-medium">gemini-3.6-flash</span>
            </div>
            <div>
              <span className="text-muted-foreground block text-[11px]">Total Tokens</span>
              <span className="font-mono text-foreground font-medium">1,248 (920 in / 328 out)</span>
            </div>
            <div>
              <span className="text-muted-foreground block text-[11px]">Est. Cost</span>
              <span className="font-mono text-foreground font-medium">$0.000412</span>
            </div>
            <div>
              <span className="text-muted-foreground block text-[11px]">Status</span>
              <Badge variant="completed" size="sm" withDot>Completed</Badge>
            </div>
          </div>

          {/* Trace Steps Waterfall */}
          <div className="space-y-3">
            <h4 className="font-semibold text-foreground text-xs uppercase tracking-wide">Execution Steps (3)</h4>
            <div className="space-y-2">
              <div className="p-3 rounded-lg border border-border bg-card space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-foreground">Step 1: User Query Ingestion</span>
                  <span className="font-mono text-muted-foreground text-[11px]">18ms</span>
                </div>
                <p className="text-muted-foreground text-[11px]">Normalized prompt tokens and checked organization rate limits.</p>
              </div>

              <div className="p-3 rounded-lg border border-border bg-card space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-indigo-500 dark:text-indigo-400">Step 2: Tool Call &rarr; get_ticket_status</span>
                  <span className="font-mono text-muted-foreground text-[11px]">184ms</span>
                </div>
                <pre className="font-mono text-[10px] p-2 rounded bg-muted/60 text-foreground overflow-x-auto">
                  {JSON.stringify({ ticket_id: "TKT-1049", format: "summary" }, null, 2)}
                </pre>
              </div>

              <div className="p-3 rounded-lg border border-border bg-card space-y-1">
                <div className="flex items-center justify-between">
                  <span className="font-medium text-foreground">Step 3: LLM Synthesis & Output Generation</span>
                  <span className="font-mono text-muted-foreground text-[11px]">210ms</span>
                </div>
                <p className="text-muted-foreground text-[11px]">Generated helpful user response incorporating tool output.</p>
              </div>
            </div>
          </div>
        </div>
      </Drawer>
    </div>
  );
}
