import { type ButtonHTMLAttributes, forwardRef } from "react";
import { Loader2 } from "lucide-react";
import { cn } from "../../lib/cn";

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "secondary" | "ghost" | "danger" | "outline";
  size?: "sm" | "md" | "lg" | "icon";
  loading?: boolean;
}

export const Button = forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant = "primary", size = "md", loading, disabled, children, ...props }, ref) => {
    const base =
      "inline-flex min-h-11 items-center justify-center gap-2 rounded-xl font-medium transition-all duration-150 focus:outline-none focus-visible:ring-2 focus-visible:ring-[var(--cw-accent)] focus-visible:ring-offset-2 focus-visible:ring-offset-[var(--cw-bg)] active:scale-[0.98] disabled:opacity-50 disabled:cursor-not-allowed cursor-pointer sm:min-h-0";

    const variants: Record<string, string> = {
      primary:
        "bg-[var(--cw-accent)] text-[var(--cw-accent-contrast)] hover:brightness-105 shadow-[0_8px_22px_-10px_var(--cw-accent)]",
      secondary:
        "bg-[var(--cw-bg-secondary)] text-[var(--cw-text)] border border-[var(--cw-border-strong)] hover:border-[var(--cw-accent)]/50",
      outline:
        "bg-transparent text-[var(--cw-text)] border border-[var(--cw-border-strong)] hover:bg-[var(--cw-bg-secondary)]",
      ghost:
        "bg-transparent text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)] hover:bg-[var(--cw-bg-secondary)]",
      danger:
        "bg-[var(--cw-danger-soft)] text-[var(--cw-danger)] border border-[var(--cw-danger)]/30 hover:bg-[var(--cw-danger)] hover:text-white",
    };

    const sizes: Record<string, string> = {
      sm: "h-10 px-3 text-xs sm:h-8",
      md: "h-11 px-4 text-sm sm:h-10",
      lg: "h-12 px-6 text-sm font-semibold",
      icon: "h-11 w-11 p-0 sm:h-9 sm:w-9",
    };

    return (
      <button
        ref={ref}
        className={cn(base, variants[variant], sizes[size], className)}
        disabled={disabled || loading}
        {...props}
      >
        {loading && <Loader2 className="h-4 w-4 animate-spin" />}
        {children}
      </button>
    );
  }
);
Button.displayName = "Button";
