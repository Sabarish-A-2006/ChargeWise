import { motion } from "framer-motion";
import { Zap } from "lucide-react";
import { cn } from "../../lib/cn";

export function BatteryGauge({
  percentage,
  targetPercentage = 80,
  isCharging = false,
  size = 180,
  label,
  sublabel,
  className,
}: {
  percentage: number | null | undefined;
  targetPercentage?: number;
  isCharging?: boolean;
  size?: number;
  label?: string;
  sublabel?: string;
  className?: string;
}) {
  const safePct = percentage !== null && percentage !== undefined ? Math.max(0, Math.min(100, percentage)) : 0;
  const strokeWidth = Math.max(8, Math.round(size * 0.068));
  const radius = (size - strokeWidth * 2) / 2;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (safePct / 100) * circumference;

  const isLow = percentage !== null && percentage !== undefined && safePct <= 20 && !isCharging;
  const isAtTarget = percentage !== null && percentage !== undefined && safePct >= targetPercentage;
  const accentColor = isLow
    ? "var(--cw-danger)"
    : isAtTarget
      ? "var(--cw-accent-2)"
      : "var(--cw-accent)";

  // Target notch angle on ring
  const targetAngleRad = ((targetPercentage / 100) * 360 - 90) * (Math.PI / 180);
  const cx = size / 2;
  const cy = size / 2;
  const notchX = cx + Math.cos(targetAngleRad) * radius;
  const notchY = cy + Math.sin(targetAngleRad) * radius;

  return (
    <div className={cn("relative inline-flex flex-col items-center justify-center", className)}>
      <div className="relative" style={{ width: size, height: size }}>
        {/* Subtle ambient core glow when charging */}
        {isCharging && (
          <motion.div
            aria-hidden
            animate={{ opacity: [0.22, 0.42, 0.22], scale: [0.96, 1.03, 0.96] }}
            transition={{ duration: 2.6, repeat: Infinity, ease: "easeInOut" }}
            className="pointer-events-none absolute inset-4 rounded-full blur-2xl"
            style={{ background: "var(--cw-accent)" }}
          />
        )}

        <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90">
          <defs>
            <linearGradient id={`cwGauge-${size}`} x1="0%" y1="0%" x2="100%" y2="100%">
              <stop offset="0%" stopColor={accentColor} />
              <stop offset="100%" stopColor={isLow ? "#FF8A98" : "var(--cw-accent-2)"} />
            </linearGradient>
          </defs>

          {/* Outer subtle track */}
          <circle
            cx={cx}
            cy={cy}
            r={radius}
            fill="none"
            stroke="var(--cw-border-strong)"
            strokeWidth={strokeWidth}
            strokeOpacity="0.65"
          />

          {/* Progress arc */}
          {percentage !== null && percentage !== undefined && (
            <motion.circle
              cx={cx}
              cy={cy}
              r={radius}
              fill="none"
              stroke={`url(#cwGauge-${size})`}
              strokeWidth={strokeWidth}
              strokeLinecap="round"
              strokeDasharray={circumference}
              initial={{ strokeDashoffset: circumference }}
              animate={{ strokeDashoffset: dashOffset }}
              transition={{ duration: 0.95, ease: [0.22, 1, 0.36, 1] }}
            />
          )}

          {/* Target marker tick */}
          <circle
            cx={notchX}
            cy={notchY}
            r={Math.max(3, strokeWidth * 0.36)}
            fill="var(--cw-bg)"
            stroke="var(--cw-warning)"
            strokeWidth="2"
          />
        </svg>

        {/* Center telemetry readout */}
        <div className="absolute inset-0 flex flex-col items-center justify-center text-center">
          {isCharging && (
            <motion.div
              animate={{ y: [0, -2, 0], opacity: [0.85, 1, 0.85] }}
              transition={{ duration: 1.6, repeat: Infinity }}
              className="mb-1 flex items-center gap-1 rounded-full bg-[var(--cw-accent-soft)] px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[var(--cw-accent)]"
            >
              <Zap className="h-3 w-3 fill-current" />
              Charging
            </motion.div>
          )}
          <span
            className="font-mono-num font-bold tracking-tight text-[var(--cw-text)]"
            style={{ fontSize: Math.max(20, Math.round(size * 0.22)), lineHeight: 1 }}
          >
            {percentage !== null && percentage !== undefined ? `${Math.round(safePct)}%` : "—"}
          </span>
          {label && (
            <span className="mt-1.5 text-xs font-medium text-[var(--cw-text-secondary)]">
              {label}
            </span>
          )}
          {sublabel && (
            <span className="mt-0.5 text-[10px] font-mono-num text-[var(--cw-text-secondary)]/80">
              {sublabel}
            </span>
          )}
        </div>
      </div>
    </div>
  );
}

export function BatteryCellBar({
  percentage,
  isCharging = false,
  targetPercentage = 80,
}: {
  percentage: number | null | undefined;
  isCharging?: boolean;
  targetPercentage?: number;
}) {
  const safe = percentage !== null && percentage !== undefined ? Math.max(0, Math.min(100, percentage)) : 0;
  const isLow = percentage !== null && percentage !== undefined && safe <= 20 && !isCharging;
  return (
    <div className="flex items-center gap-2">
      <div className="relative h-3.5 flex-1 overflow-hidden rounded-full bg-[var(--cw-bg-secondary)] border border-[var(--cw-border-strong)]">
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${safe}%` }}
          transition={{ duration: 0.7, ease: "easeOut" }}
          className="h-full rounded-full"
          style={{
            background: isLow
              ? "var(--cw-danger)"
              : "linear-gradient(90deg, var(--cw-accent), var(--cw-accent-2))",
          }}
        />
        {/* Target tick */}
        <div
          className="absolute top-0 bottom-0 w-0.5 bg-[var(--cw-warning)]"
          style={{ left: `${targetPercentage}%` }}
          title={`Target: ${targetPercentage}%`}
        />
      </div>
      <span className="font-mono-num w-10 text-right text-xs font-semibold text-[var(--cw-text)]">
        {percentage !== null && percentage !== undefined ? `${Math.round(safe)}%` : "—"}
      </span>
    </div>
  );
}
