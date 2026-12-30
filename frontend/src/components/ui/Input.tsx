import { forwardRef, type InputHTMLAttributes, type SelectHTMLAttributes } from "react";
import { cn } from "../../lib/cn";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement> & { label?: string; error?: string }>(
  ({ className, label, error, id, ...props }, ref) => {
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={id} className="block text-xs font-medium text-[var(--cw-text-secondary)]">
            {label}
          </label>
        )}
        <input
          ref={ref}
          id={id}
          className={cn(
            "h-11 w-full rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] px-3.5 text-base text-[var(--cw-text)] placeholder:text-[var(--cw-text-secondary)]/70 transition focus:border-[var(--cw-accent)] focus:outline-none focus:ring-2 focus:ring-[var(--cw-accent)]/20 sm:h-10 sm:text-sm",
            error && "border-[var(--cw-danger)]",
            className
          )}
          {...props}
        />
        {error && <p className="text-xs text-[var(--cw-danger)]">{error}</p>}
      </div>
    );
  }
);
Input.displayName = "Input";

export const Select = forwardRef<HTMLSelectElement, SelectHTMLAttributes<HTMLSelectElement> & { label?: string }>(
  ({ className, label, id, children, ...props }, ref) => {
    return (
      <div className="space-y-1.5">
        {label && (
          <label htmlFor={id} className="block text-xs font-medium text-[var(--cw-text-secondary)]">
            {label}
          </label>
        )}
        <select
          ref={ref}
          id={id}
          className={cn(
            "h-11 w-full rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] px-3 text-base text-[var(--cw-text)] transition focus:border-[var(--cw-accent)] focus:outline-none focus:ring-2 focus:ring-[var(--cw-accent)]/20 sm:h-10 sm:text-sm",
            className
          )}
          {...props}
        >
          {children}
        </select>
      </div>
    );
  }
);
Select.displayName = "Select";
