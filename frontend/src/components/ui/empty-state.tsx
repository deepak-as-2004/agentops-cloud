import React from "react";
import { cn } from "@/lib/utils";
import { Button } from "./button";

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description?: string;
  actionLabel?: string;
  onAction?: () => void;
  actionHref?: string;
  secondaryActionLabel?: string;
  onSecondaryAction?: () => void;
  className?: string;
}

export function EmptyState({
  icon,
  title,
  description,
  actionLabel,
  onAction,
  actionHref,
  secondaryActionLabel,
  onSecondaryAction,
  className,
}: EmptyStateProps) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center text-center p-12 rounded-xl border border-dashed border-border/80 bg-card/40 transition-colors",
        className
      )}
    >
      {icon && (
        <div className="w-12 h-12 rounded-xl bg-secondary flex items-center justify-center text-muted-foreground mb-4 border border-border/50">
          {icon}
        </div>
      )}
      <h3 className="text-sm font-semibold text-foreground tracking-tight">{title}</h3>
      {description && (
        <p className="text-xs text-muted-foreground max-w-sm mt-1.5 leading-relaxed">{description}</p>
      )}
      {(actionLabel || secondaryActionLabel) && (
        <div className="flex items-center gap-2.5 mt-5">
          {secondaryActionLabel && (
            <Button variant="outline" size="sm" onClick={onSecondaryAction}>
              {secondaryActionLabel}
            </Button>
          )}
          {actionLabel && (
            actionHref ? (
              <a href={actionHref}>
                <Button size="sm">{actionLabel}</Button>
              </a>
            ) : (
              <Button size="sm" onClick={onAction}>
                {actionLabel}
              </Button>
            )
          )}
        </div>
      )}
    </div>
  );
}
