import type { HTMLAttributes, ReactNode } from "react";
import { cn } from "../../lib/cn";

export function Card({
  className,
  glass = false,
  interactive = false,
  children,
  ...props
}: HTMLAttributes<HTMLDivElement> & { glass?: boolean; interactive?: boolean; children: ReactNode }) {
  return (
    <div
      className={cn(
        "rounded-2xl p-4 transition-all duration-200 sm:p-5",
        glass ? "cw-glass" : "cw-surface",
        interactive && "hover:border-[var(--cw-border-strong)] hover:-translate-y-0.5 cursor-pointer",
        className
      )}
      {...props}
    >
      {children}
    </div>
  );
}

export function CardHeader({
  title,
  subtitle,
  action,
  className,
}: {
  title: string;
  subtitle?: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div className={cn("mb-4 flex flex-wrap items-start justify-between gap-3", className)}>
      <div>
        <h3 className="font-display text-[15px] font-semibold tracking-tight text-[var(--cw-text)]">{title}</h3>
        {subtitle && <p className="mt-0.5 text-xs text-[var(--cw-text-secondary)]">{subtitle}</p>}
      </div>
      {action}
    </div>
  );
}
