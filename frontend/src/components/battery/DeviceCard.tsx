import { Clock, Cpu, Laptop, Smartphone, Tablet, Thermometer, Watch, Zap } from "lucide-react";
import { formatDuration, formatRate, formatRelativeTime, formatTemp } from "../../lib/format";
import type { Device } from "../../lib/types";
import { ConnectionBadge } from "../ui/Badge";
import { Card } from "../ui/Card";
import { BatteryCellBar } from "./BatteryGauge";

export function deviceIcon(type: string) {
  switch (type) {
    case "smartphone":
      return Smartphone;
    case "tablet":
      return Tablet;
    case "wearable":
      return Watch;
    case "other":
      return Cpu;
    default:
      return Laptop;
  }
}

export function DeviceCard({
  device,
  onClick,
  actions,
}: {
  device: Device;
  onClick?: () => void;
  actions?: React.ReactNode;
}) {
  const Icon = deviceIcon(device.device_type);
  const charging = Boolean(device.last_is_charging);

  return (
    <Card interactive={Boolean(onClick)} onClick={onClick} className="flex flex-col gap-4">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-center gap-3 min-w-0">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] text-[var(--cw-accent)]">
            <Icon className="h-5 w-5" />
          </div>
          <div className="min-w-0">
            <h4 className="truncate font-display text-sm font-semibold text-[var(--cw-text)]">{device.name}</h4>
            <p className="truncate text-xs text-[var(--cw-text-secondary)]">
              {device.os_platform || device.device_type} · Target {device.target_percentage}%
            </p>
          </div>
        </div>
        <ConnectionBadge status={device.connection_status} />
      </div>

      <BatteryCellBar
        percentage={device.last_battery_percentage}
        isCharging={charging}
        targetPercentage={device.target_percentage}
      />

      <div className="grid grid-cols-3 gap-2 rounded-xl bg-[var(--cw-bg-secondary)]/70 p-2.5 text-xs">
        <div>
          <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
            <Zap className="h-3 w-3" /> State
          </span>
          <p className="mt-0.5 font-medium text-[var(--cw-text)]">
            {device.last_battery_percentage === null
              ? "Waiting"
              : charging
                ? "Charging"
                : device.last_power_plugged
                  ? "Plugged"
                  : "On Battery"}
          </p>
        </div>
        <div>
          <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
            <Clock className="h-3 w-3" /> {charging ? "Charge ETA" : "Runtime"}
          </span>
          <p className="mt-0.5 font-mono-num font-medium text-[var(--cw-text)]">
            {charging && device.latest_prediction_eta_minutes
              ? formatDuration(device.latest_prediction_eta_minutes)
              : !device.last_power_plugged && device.last_time_remaining_minutes
                ? formatDuration(device.last_time_remaining_minutes)
                : "—"}
          </p>
        </div>
        <div>
          <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
            <Thermometer className="h-3 w-3" /> Health
          </span>
          <p className="mt-0.5 font-mono-num font-medium text-[var(--cw-text)]">
            {device.last_battery_health_pct !== null
              ? `${Math.round(device.last_battery_health_pct)}%`
              : device.last_temperature_c !== null
                ? formatTemp(device.last_temperature_c)
                : "N/A"}
          </p>
        </div>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 pt-0.5 text-[11px] text-[var(--cw-text-secondary)]">
        <span className="min-w-0 flex-1 break-words">
          Updated {formatRelativeTime(device.last_seen_at)}
          {device.last_cycle_count !== null ? ` · ${device.last_cycle_count} cycles` : ""}
          {device.last_power_watts !== null ? ` · ${Math.abs(device.last_power_watts).toFixed(1)}W` : ""}
          {charging && device.last_charging_rate_pct_per_min ? ` · ${formatRate(device.last_charging_rate_pct_per_min)}` : ""}
        </span>
        {actions && (
          <div onClick={(e) => e.stopPropagation()} className="flex items-center gap-1.5">
            {actions}
          </div>
        )}
      </div>
    </Card>
  );
}
