import React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "completed"
  | "active"
  | "running"
  | "queued"
  | "failed"
  | "warning"
  | "paused"
  | "draft"
  | "neutral"
  | "info"
  | "outline";

interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
  size?: "sm" | "md";
  withDot?: boolean;
}

export function Badge({
  className,
  variant = "neutral",
  size = "sm",
  withDot = false,
  children,
  ...props
}: BadgeProps) {
  const styles: Record<BadgeVariant, { bg: string; dot: string }> = {
    completed: {
      bg: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20",
      dot: "bg-emerald-500",
    },
    active: {
      bg: "bg-emerald-500/10 text-emerald-600 dark:text-emerald-400 border-emerald-500/20",
      dot: "bg-emerald-500 animate-pulse",
    },
    running: {
      bg: "bg-sky-500/10 text-sky-600 dark:text-sky-400 border-sky-500/20",
      dot: "bg-sky-500 animate-pulse",
    },
    queued: {
      bg: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
      dot: "bg-amber-500",
    },
    warning: {
      bg: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
      dot: "bg-amber-500",
    },
    paused: {
      bg: "bg-amber-500/10 text-amber-600 dark:text-amber-400 border-amber-500/20",
      dot: "bg-amber-500",
    },
    failed: {
      bg: "bg-rose-500/10 text-rose-600 dark:text-rose-400 border-rose-500/20",
      dot: "bg-rose-500",
    },
    draft: {
      bg: "bg-zinc-500/10 text-zinc-600 dark:text-zinc-400 border-zinc-500/20",
      dot: "bg-zinc-400",
    },
    neutral: {
      bg: "bg-zinc-500/10 text-zinc-600 dark:text-zinc-300 border-zinc-500/20",
      dot: "bg-zinc-400",
    },
    info: {
      bg: "bg-indigo-500/10 text-indigo-600 dark:text-indigo-400 border-indigo-500/20",
      dot: "bg-indigo-500",
    },
    outline: {
      bg: "bg-transparent text-foreground border-border",
      dot: "bg-foreground",
    },
  };

  const sizes = {
    sm: "text-[11px] px-2 py-0.5 font-medium gap-1.5",
    md: "text-xs px-2.5 py-1 font-medium gap-2",
  };

  const chosenStyle = styles[variant] || styles.neutral;

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border leading-none transition-colors",
        chosenStyle.bg,
        sizes[size],
        className
      )}
      {...props}
    >
      {withDot && <span className={cn("w-1.5 h-1.5 rounded-full shrink-0", chosenStyle.dot)} />}
      <span>{children}</span>
    </span>
  );
}

/**
 * Convenient StatusBadge helper to normalize string statuses from API
 */
export function StatusBadge({ status, errorCategory }: { status: string; errorCategory?: string | null }) {
  const normalized = status?.toLowerCase() as BadgeVariant;
  const validStatus: BadgeVariant = [
    "completed",
    "active",
    "running",
    "queued",
    "failed",
    "warning",
    "paused",
    "draft",
    "neutral",
    "info",
  ].includes(normalized)
    ? normalized
    : "neutral";

  return (
    <div className="inline-flex flex-col gap-1 items-start">
      <Badge variant={validStatus} withDot>
        {status}
      </Badge>
      {validStatus === "failed" && errorCategory && (
        <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-rose-500/10 text-rose-500 dark:text-rose-400 border border-rose-500/20">
          {errorCategory}
        </span>
      )}
    </div>
  );
}
