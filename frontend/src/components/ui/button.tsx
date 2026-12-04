import React from "react";
import { cn } from "@/lib/utils";
import { Loader2 } from "lucide-react";

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "default" | "secondary" | "outline" | "ghost" | "destructive" | "link";
  size?: "xs" | "sm" | "md" | "lg" | "icon";
  isLoading?: boolean;
  leftIcon?: React.ReactNode;
  rightIcon?: React.ReactNode;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = "default",
      size = "md",
      isLoading = false,
      disabled,
      leftIcon,
      rightIcon,
      children,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      "inline-flex items-center justify-center font-medium rounded-lg transition-colors duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2 disabled:opacity-50 disabled:pointer-events-none select-none cursor-pointer active:scale-[0.98]";

    const variants = {
      default:
        "bg-indigo-600 text-white hover:bg-indigo-700 shadow-sm border border-transparent dark:bg-indigo-600 dark:hover:bg-indigo-500",
      secondary:
        "bg-secondary text-secondary-foreground hover:bg-secondary/80 border border-border shadow-xs",
      outline:
        "border border-border bg-transparent text-foreground hover:bg-secondary hover:text-foreground",
      ghost:
        "bg-transparent text-muted-foreground hover:text-foreground hover:bg-secondary",
      destructive:
        "bg-destructive text-destructive-foreground hover:bg-destructive/90 shadow-xs border border-transparent",
      link:
        "bg-transparent text-indigo-500 hover:text-indigo-600 underline-offset-4 hover:underline p-0 h-auto active:scale-100",
    };

    const sizes = {
      xs: "text-xs px-2 py-1 gap-1 h-7",
      sm: "text-xs px-3 py-1.5 gap-1.5 h-8",
      md: "text-sm px-4 py-2 gap-2 h-9",
      lg: "text-sm px-5 py-2.5 gap-2 h-10",
      icon: "h-9 w-9 p-0",
    };

    return (
      <button
        ref={ref}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        disabled={disabled || isLoading}
        {...props}
      >
        {isLoading && <Loader2 className="w-4 h-4 animate-spin text-current" />}
        {!isLoading && leftIcon && <span className="inline-flex shrink-0">{leftIcon}</span>}
        {children && <span>{children}</span>}
        {!isLoading && rightIcon && <span className="inline-flex shrink-0">{rightIcon}</span>}
      </button>
    );
  }
);

Button.displayName = "Button";
