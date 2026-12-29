import type { ReactNode } from "react";
import { cn } from "../../lib/cn";
import type { ConnectionStatus } from "../../lib/types";

type Tone = "neutral" | "accent" | "teal" | "warning" | "danger";

export function Badge({
  tone = "neutral",
  pulse = false,
  className,
  children,
}: {
  tone?: Tone;
  pulse?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const tones: Record<Tone, string> = {
    neutral: "bg-[var(--cw-bg-secondary)] text-[var(--cw-text-secondary)] border-[var(--cw-border)]",
    accent: "bg-[var(--cw-accent-soft)] text-[var(--cw-accent)] border-[var(--cw-accent)]/25",
    teal: "bg-[var(--cw-accent-2)]/12 text-[var(--cw-accent-2)] border-[var(--cw-accent-2)]/30",
    warning: "bg-[var(--cw-warning-soft)] text-[var(--cw-warning)] border-[var(--cw-warning)]/30",
    danger: "bg-[var(--cw-danger-soft)] text-[var(--cw-danger)] border-[var(--cw-danger)]/30",
  };
  const dotColor: Record<Tone, string> = {
    neutral: "bg-[var(--cw-text-secondary)]",
    accent: "bg-[var(--cw-accent)]",
    teal: "bg-[var(--cw-accent-2)]",
    warning: "bg-[var(--cw-warning)]",
    danger: "bg-[var(--cw-danger)]",
  };

  return (
    <span
      className={cn(
        "inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold tracking-wide",
        tones[tone],
        className
      )}
    >
      {pulse && <span className={cn("h-1.5 w-1.5 rounded-full animate-pulse", dotColor[tone])} />}
      {children}
    </span>
  );
}

export function ConnectionBadge({ status }: { status: ConnectionStatus }) {
  switch (status) {
    case "live":
      return (
        <Badge tone="accent" pulse>
          LIVE
        </Badge>
      );
    case "stale":
      return <Badge tone="warning">STALE</Badge>;
    default:
      return <Badge tone="neutral">AWAITING AGENT</Badge>;
  }
}
