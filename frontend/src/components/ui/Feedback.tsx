import type { ReactNode } from "react";
import { cn } from "../../lib/cn";

export function Skeleton({ className }: { className?: string }) {
  return <div className={cn("cw-skeleton rounded-xl", className)} />;
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center rounded-2xl border border-dashed border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/45 px-6 py-12 text-center",
        className
      )}
    >
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-[var(--cw-border-strong)] bg-[var(--cw-card)] text-[var(--cw-accent)]">
        {icon}
      </div>
      <h3 className="font-display text-base font-semibold text-[var(--cw-text)]">{title}</h3>
      <p className="mt-1.5 max-w-md text-sm text-[var(--cw-text-secondary)]">{description}</p>
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Toggle({
  checked,
  onChange,
  label,
  description,
  disabled,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  label?: string;
  description?: string;
  disabled?: boolean;
}) {
  return (
    <div className="flex items-center justify-between gap-4">
      {(label || description) && (
        <div>
          {label && <p className="text-sm font-medium text-[var(--cw-text)]">{label}</p>}
          {description && <p className="text-xs text-[var(--cw-text-secondary)]">{description}</p>}
        </div>
      )}
      <button
        type="button"
        role="switch"
        aria-checked={checked}
        disabled={disabled}
        onClick={() => onChange(!checked)}
        className={cn(
          "relative inline-flex h-6 w-11 shrink-0 cursor-pointer items-center rounded-full border transition-colors duration-200 disabled:opacity-50 disabled:cursor-not-allowed",
          checked
            ? "bg-[var(--cw-accent)] border-[var(--cw-accent)]"
            : "bg-[var(--cw-bg-secondary)] border-[var(--cw-border-strong)]"
        )}
      >
        <span
          className={cn(
            "inline-block h-4 w-4 rounded-full shadow-sm transition-transform duration-200",
            checked
              ? "translate-x-6 bg-[var(--cw-accent-contrast)]"
              : "translate-x-1 bg-[var(--cw-text-secondary)]"
          )}
        />
      </button>
    </div>
  );
}
