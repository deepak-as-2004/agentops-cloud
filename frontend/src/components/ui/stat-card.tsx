import React from "react";
import { cn } from "@/lib/utils";
import { TrendingUp, TrendingDown, Minus } from "lucide-react";

export interface StatCardProps {
  label: string;
  value: string | number;
  subValue?: string;
  trend?: {
    value: number; // e.g. 12.4
    direction: "up" | "down" | "neutral";
    label?: string; // e.g. "vs previous period"
  } | null;
  icon?: React.ReactNode;
  badge?: React.ReactNode;
  className?: string;
  isLoading?: boolean;
}

export function StatCard({
  label,
  value,
  subValue,
  trend,
  icon,
  badge,
  className,
  isLoading = false,
}: StatCardProps) {
  if (isLoading) {
    return (
      <div className={cn("rounded-xl border border-border bg-card p-5 animate-pulse space-y-2", className)}>
        <div className="h-3.5 bg-muted rounded w-1/2" />
        <div className="h-7 bg-muted rounded w-3/4 mt-2" />
        <div className="h-3 bg-muted rounded w-1/3 mt-2" />
      </div>
    );
  }

  return (
    <div
      className={cn(
        "rounded-xl border border-border bg-card p-5 shadow-xs transition-colors hover:border-border/80",
        className
      )}
    >
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-muted-foreground tracking-wide uppercase">{label}</span>
        {icon && <span className="text-muted-foreground/80">{icon}</span>}
        {badge && <span>{badge}</span>}
      </div>

      <div className="mt-2.5 flex items-baseline gap-2">
        <span className="text-2xl font-bold tracking-tight text-foreground tabular-nums font-mono">{value}</span>
        {subValue && <span className="text-xs text-muted-foreground font-normal">{subValue}</span>}
      </div>

      {trend && (
        <div className="mt-2 flex items-center gap-1.5 text-xs">
          {trend.direction === "up" && (
            <span className="inline-flex items-center gap-0.5 font-medium text-emerald-500 dark:text-emerald-400">
              <TrendingUp className="w-3.5 h-3.5" />
              <span>+{trend.value}%</span>
            </span>
          )}
          {trend.direction === "down" && (
            <span className="inline-flex items-center gap-0.5 font-medium text-rose-500 dark:text-rose-400">
              <TrendingDown className="w-3.5 h-3.5" />
              <span>-{trend.value}%</span>
            </span>
          )}
          {trend.direction === "neutral" && (
            <span className="inline-flex items-center gap-0.5 font-medium text-muted-foreground">
              <Minus className="w-3.5 h-3.5" />
              <span>0%</span>
            </span>
          )}
          {trend.label && <span className="text-muted-foreground/75 font-normal">{trend.label}</span>}
        </div>
      )}
    </div>
  );
}
