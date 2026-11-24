"use client";

import React from "react";
import { useTheme } from "@/lib/theme";
import { Sun, Moon, Monitor } from "lucide-react";
import { cn } from "@/lib/utils";

interface ThemeToggleProps {
  className?: string;
  variant?: "icon" | "dropdown" | "segmented";
}

export function ThemeToggle({ className, variant = "icon" }: ThemeToggleProps) {
  const { theme, resolvedTheme, setTheme, toggleTheme } = useTheme();

  if (variant === "segmented") {
    return (
      <div
        className={cn(
          "inline-flex items-center p-0.5 rounded-lg border border-border bg-secondary text-muted-foreground",
          className
        )}
      >
        <button
          type="button"
          onClick={() => setTheme("light")}
          title="Light theme"
          className={cn(
            "p-1.5 rounded-md transition-colors cursor-pointer",
            theme === "light" && "bg-card text-foreground shadow-xs"
          )}
        >
          <Sun className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={() => setTheme("dark")}
          title="Dark theme"
          className={cn(
            "p-1.5 rounded-md transition-colors cursor-pointer",
            theme === "dark" && "bg-card text-foreground shadow-xs"
          )}
        >
          <Moon className="w-3.5 h-3.5" />
        </button>
        <button
          type="button"
          onClick={() => setTheme("system")}
          title="System preference"
          className={cn(
            "p-1.5 rounded-md transition-colors cursor-pointer",
            theme === "system" && "bg-card text-foreground shadow-xs"
          )}
        >
          <Monitor className="w-3.5 h-3.5" />
        </button>
      </div>
    );
  }

  return (
    <button
      type="button"
      onClick={toggleTheme}
      className={cn(
        "inline-flex items-center justify-center w-8 h-8 rounded-lg border border-border bg-card text-muted-foreground hover:text-foreground hover:bg-secondary transition-colors cursor-pointer focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500",
        className
      )}
      title={`Current: ${resolvedTheme} mode. Click to toggle.`}
      aria-label="Toggle theme"
    >
      {resolvedTheme === "dark" ? (
        <Sun className="w-4 h-4 text-amber-400 transition-transform duration-200" />
      ) : (
        <Moon className="w-4 h-4 text-indigo-500 transition-transform duration-200" />
      )}
    </button>
  );
}
