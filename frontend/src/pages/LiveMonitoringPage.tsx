import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  BatteryCharging,
  Clock,
  Cpu,
  Gauge,
  HeartPulse,
  PlugZap,
  RefreshCw,
  Thermometer,
  Timer,
  Wifi,
  Zap,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useLive } from "../contexts/LiveContext";
import { apiFetch } from "../lib/api";
import {
  formatCountdown,
  formatDateTime,
  formatDuration,
  formatRate,
  formatRelativeTime,
  formatTemp,
  formatTime,
} from "../lib/format";
import type { BatteryReading, Device, Prediction } from "../lib/types";
import { BatteryGauge } from "../components/battery/BatteryGauge";
import { Badge, ConnectionBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, Skeleton } from "../components/ui/Feedback";

export function LiveMonitoringPage() {
  const [params, setParams] = useSearchParams();
  const queryClient = useQueryClient();
  const { wsStatus, lastUpdateAt, pushToast } = useLive();
  const [nowMs, setNowMs] = useState(Date.now());

  const { data: devices = [], isLoading } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const selectedId = params.get("device") || devices[0]?.id || null;
  const selectedDevice = devices.find((d) => d.id === selectedId) || null;

  useEffect(() => {
    const t = window.setInterval(() => setNowMs(Date.now()), 1000);
    return () => window.clearInterval(t);
  }, []);

  const { data: history = [] } = useQuery({
    queryKey: ["device-history", selectedId],
    queryFn: () => apiFetch<BatteryReading[]>(`/api/battery/${selectedId}/history?limit=120`),
    enabled: Boolean(selectedId),
  });

  const { data: latestPred } = useQuery({
    queryKey: ["prediction-latest", selectedId],
    queryFn: () => apiFetch<Prediction | null>(`/api/predictions/${selectedId}/latest`),
    enabled: Boolean(selectedId),
  });

  const connectLocalMutation = useMutation({
    mutationFn: () => apiFetch<Device>("/api/devices/connect-local", { method: "POST" }),
    onSuccess: (dev) => {
      queryClient.invalidateQueries();
      setParams({ device: dev.id });
      pushToast("Device connected", `Reading genuine telemetry from ${dev.name}.`, "success");
    },
    onError: (err) => pushToast("Connection failed", err instanceof Error ? err.message : "Error", "danger"),
  });

  const pollNowMutation = useMutation({
    mutationFn: (id: string) => apiFetch<Device>(`/api/devices/${id}/poll-local`, { method: "POST" }),
    onSuccess: (dev) => {
      queryClient.invalidateQueries({ queryKey: ["devices"] });
      queryClient.invalidateQueries({ queryKey: ["device-history", dev.id] });
      queryClient.invalidateQueries({ queryKey: ["prediction-latest", dev.id] });
      pushToast("Telemetry refreshed", `${dev.name}: ${dev.last_battery_percentage?.toFixed(0)}%`, "success");
    },
    onError: (err) => pushToast("Poll failed", err instanceof Error ? err.message : "Error", "danger"),
  });

  const chartData = history.map((r) => ({
    time: formatTime(r.recorded_at),
    battery: Number(r.battery_percentage.toFixed(1)),
    watts: r.power_watts != null ? Number(Math.abs(r.power_watts).toFixed(2)) : null,
  }));

  if (isLoading) {
    return <div className="space-y-4"><Skeleton className="h-24" /><Skeleton className="h-80" /></div>;
  }

  if (devices.length === 0) {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Live Battery Monitoring</h1>
        <EmptyState
          icon={<Activity className="h-6 w-6" />}
          title="No connected devices yet"
          description="Connect this computer directly to inspect accurate live battery health, cycles, voltage, current, and power draw — or register a remote device with the Python agent."
          action={
            <div className="flex flex-wrap justify-center gap-2.5">
              <Button onClick={() => connectLocalMutation.mutate()} loading={connectLocalMutation.isPending}>
                <PlugZap className="h-4 w-4" /> Connect This Device
              </Button>
              <Link to="/devices"><Button variant="secondary">Register Remote Device</Button></Link>
            </div>
          }
        />
      </div>
    );
  }

  const isCharging = Boolean(selectedDevice?.last_is_charging);
  const onBattery = selectedDevice?.last_power_plugged === false;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Live Battery Monitor</h1>
            <Badge tone={wsStatus === "connected" ? "accent" : "warning"} pulse={wsStatus === "connected"}>
              <Wifi className="h-3 w-3" /> WS {wsStatus.toUpperCase()}
            </Badge>
          </div>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Genuine hardware telemetry polled directly from the connected device.
            {lastUpdateAt && ` Last live update ${formatRelativeTime(lastUpdateAt)}.`}
          </p>
        </div>

        {selectedDevice?.is_local_host && (
          <Button
            size="sm"
            variant="secondary"
            onClick={() => pollNowMutation.mutate(selectedDevice.id)}
            loading={pollNowMutation.isPending}
          >
            <RefreshCw className="h-3.5 w-3.5" /> Read Hardware Now
          </Button>
        )}
      </div>

      {/* Multi-device Switcher */}
      <div className="flex flex-wrap gap-2">
        {devices.map((d) => {
          const active = d.id === selectedDevice?.id;
          return (
            <button
              key={d.id}
              onClick={() => setParams({ device: d.id })}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-medium transition cursor-pointer ${
                active
                  ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]"
                  : "border-[var(--cw-border-strong)] bg-[var(--cw-card)] text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]"
              }`}
            >
              <span className={`h-2 w-2 rounded-full ${d.last_is_charging ? "bg-[var(--cw-accent)] animate-pulse" : "bg-[var(--cw-text-secondary)]"}`} />
              {d.name}
              <span className="font-mono-num opacity-80">
                {d.last_battery_percentage !== null ? `${Math.round(d.last_battery_percentage)}%` : "—"}
              </span>
            </button>
          );
        })}
      </div>

      {selectedDevice && (
        <>
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Primary Gauge Card */}
            <Card className="lg:col-span-4 flex flex-col items-center justify-between gap-5">
              <div className="w-full flex items-center justify-between gap-2">
                <div className="min-w-0">
                  <h2 className="truncate font-display text-base font-semibold text-[var(--cw-text)]">{selectedDevice.name}</h2>
                  <p className="truncate text-xs text-[var(--cw-text-secondary)]">
                    {selectedDevice.model_name ? `${selectedDevice.model_name} · ` : ""}
                    {selectedDevice.os_platform || selectedDevice.device_type}
                  </p>
                </div>
                <ConnectionBadge status={selectedDevice.connection_status} />
              </div>

              <BatteryGauge
                percentage={selectedDevice.last_battery_percentage}
                targetPercentage={selectedDevice.target_percentage}
                isCharging={isCharging}
                size={224}
                label={`Target ${selectedDevice.target_percentage}%`}
                sublabel={
                  isCharging && latestPred?.predicted_completion_at
                    ? `T-${formatCountdown(latestPred.predicted_completion_at, nowMs)}`
                    : onBattery && selectedDevice.last_time_remaining_minutes
                      ? `${formatDuration(selectedDevice.last_time_remaining_minutes)} left`
                      : selectedDevice.last_power_plugged
                        ? "AC Connected"
                        : "On Battery"
                }
              />

              <div className="w-full grid grid-cols-2 gap-3 text-xs">
                <div className="rounded-xl bg-[var(--cw-bg-secondary)]/80 p-3">
                  <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                    <Timer className="h-3 w-3" /> {isCharging ? "Charge ETA" : "Runtime Left"}
                  </span>
                  <p className="mt-1 font-mono-num text-sm font-bold text-[var(--cw-accent)]">
                    {isCharging && latestPred?.predicted_completion_at
                      ? formatCountdown(latestPred.predicted_completion_at, nowMs)
                      : onBattery && selectedDevice.last_time_remaining_minutes
                        ? formatDuration(selectedDevice.last_time_remaining_minutes)
                        : "—"}
                  </p>
                </div>
                <div className="rounded-xl bg-[var(--cw-bg-secondary)]/80 p-3">
                  <span className="flex items-center gap-1 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                    <Clock className="h-3 w-3" /> Last Read
                  </span>
                  <p className="mt-1 text-xs font-semibold text-[var(--cw-text)]">
                    {formatRelativeTime(selectedDevice.last_seen_at)}
                  </p>
                </div>
              </div>
            </Card>

            {/* Primary Live Metrics + Chart */}
            <div className="lg:col-span-8 space-y-6">
              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <Card className="p-4">
                  <span className="flex items-center gap-1.5 text-[11px] text-[var(--cw-text-secondary)]">
                    <Zap className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Power State
                  </span>
                  <p className="mt-2 font-display text-base font-bold text-[var(--cw-text)]">
                    {selectedDevice.last_battery_percentage === null
                      ? "No reading"
                      : isCharging
                        ? "Charging"
                        : selectedDevice.last_power_plugged
                          ? "AC / Not Charging"
                          : "Discharging"}
                  </p>
                  <p className="text-[10px] text-[var(--cw-text-secondary)]">
                    {selectedDevice.last_power_watts !== null
                      ? `${selectedDevice.last_power_watts >= 0 ? "+" : ""}${selectedDevice.last_power_watts.toFixed(2)} W`
                      : "Power N/A"}
                  </p>
                </Card>

                <Card className="p-4">
                  <span className="flex items-center gap-1.5 text-[11px] text-[var(--cw-text-secondary)]">
                    <HeartPulse className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" /> Battery Health
                  </span>
                  <p className="mt-2 font-mono-num text-base font-bold text-[var(--cw-text)]">
                    {selectedDevice.last_battery_health_pct !== null
                      ? `${selectedDevice.last_battery_health_pct.toFixed(0)}%`
                      : "Not reported"}
                  </p>
                  <p className="text-[10px] text-[var(--cw-text-secondary)]">
                    {selectedDevice.battery_condition ? `Condition: ${selectedDevice.battery_condition}` : "OS condition N/A"}
                  </p>
                </Card>

                <Card className="p-4">
                  <span className="flex items-center gap-1.5 text-[11px] text-[var(--cw-text-secondary)]">
                    <BatteryCharging className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Cycle Count
                  </span>
                  <p className="mt-2 font-mono-num text-base font-bold text-[var(--cw-text)]">
                    {selectedDevice.last_cycle_count ?? "Not reported"}
                  </p>
                  <p className="text-[10px] text-[var(--cw-text-secondary)]">
                    {selectedDevice.battery_chip ? `Controller: ${selectedDevice.battery_chip}` : "Measured by hardware"}
                  </p>
                </Card>

                <Card className="p-4">
                  <span className="flex items-center gap-1.5 text-[11px] text-[var(--cw-text-secondary)]">
                    <Thermometer className="h-3.5 w-3.5 text-[var(--cw-warning)]" /> Temperature
                  </span>
                  <p className="mt-2 font-mono-num text-base font-bold text-[var(--cw-text)]">
                    {formatTemp(selectedDevice.last_temperature_c)}
                  </p>
                  <p className="text-[10px] text-[var(--cw-text-secondary)]">
                    {selectedDevice.last_temperature_c === null ? "Not exposed by OS" : "Live sensor"}
                  </p>
                </Card>
              </div>

              <Card>
                <CardHeader
                  title="Recorded Battery Percentage Curve"
                  subtitle={`${history.length} genuine reading(s) recorded · Target ${selectedDevice.target_percentage}%`}
                />
                <div className="h-64 w-full">
                  {chartData.length > 0 ? (
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={chartData}>
                        <defs>
                          <linearGradient id="cwLiveGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="var(--cw-accent-2)" stopOpacity={0.35} />
                            <stop offset="95%" stopColor="var(--cw-accent-2)" stopOpacity={0} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" vertical={false} />
                        <XAxis dataKey="time" stroke="var(--cw-text-secondary)" fontSize={10} tickLine={false} axisLine={false} />
                        <YAxis domain={[0, 100]} stroke="var(--cw-text-secondary)" fontSize={11} tickLine={false} axisLine={false} />
                        <Tooltip
                          contentStyle={{
                            backgroundColor: "var(--cw-card)",
                            borderColor: "var(--cw-border-strong)",
                            borderRadius: "12px",
                            fontSize: "12px",
                            color: "var(--cw-text)",
                          }}
                        />
                        <Area
                          type="monotone"
                          dataKey="battery"
                          name="Battery %"
                          stroke="var(--cw-accent-2)"
                          strokeWidth={2.5}
                          fill="url(#cwLiveGrad)"
                        />
                      </AreaChart>
                    </ResponsiveContainer>
                  ) : (
                    <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[var(--cw-border-strong)] text-xs text-[var(--cw-text-secondary)]">
                      Awaiting first reading from the device.
                    </div>
                  )}
                </div>
              </Card>
            </div>
          </div>

          {/* Detailed Hardware Telemetry Inspector */}
          <Card>
            <CardHeader
              title="Hardware Battery Specifications & Electrical Telemetry"
              subtitle={`Last polled ${formatDateTime(selectedDevice.last_seen_at)} · Values reported directly by OS/firmware (never estimated)`}
            />
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4 text-xs">
              <div className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 p-3.5">
                <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                  <Gauge className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Voltage
                </span>
                <p className="mt-1.5 font-mono-num text-lg font-bold text-[var(--cw-text)]">
                  {selectedDevice.last_voltage_mv !== null ? `${(selectedDevice.last_voltage_mv / 1000).toFixed(3)} V` : "Not reported"}
                </p>
                <p className="text-[10px] text-[var(--cw-text-secondary)]">
                  {selectedDevice.last_voltage_mv !== null ? `${Math.round(selectedDevice.last_voltage_mv)} mV` : "—"}
                </p>
              </div>

              <div className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 p-3.5">
                <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                  <Activity className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" /> Current (Signed)
                </span>
                <p className="mt-1.5 font-mono-num text-lg font-bold text-[var(--cw-text)]">
                  {selectedDevice.last_amperage_ma !== null ? `${Math.round(selectedDevice.last_amperage_ma)} mA` : "Not reported"}
                </p>
                <p className="text-[10px] text-[var(--cw-text-secondary)]">
                  {selectedDevice.last_amperage_ma === null
                    ? "—"
                    : selectedDevice.last_amperage_ma < 0
                      ? "Negative = discharging"
                      : "Positive = charging"}
                </p>
              </div>

              <div className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 p-3.5">
                <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                  <Cpu className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Capacity (Current / Full / Design)
                </span>
                <p className="mt-1.5 font-mono-num text-base font-bold text-[var(--cw-text)]">
                  {selectedDevice.full_charge_capacity_mah && selectedDevice.design_capacity_mah
                    ? `${selectedDevice.current_capacity_mah ?? "—"} / ${selectedDevice.full_charge_capacity_mah} / ${selectedDevice.design_capacity_mah} mAh`
                    : "Not reported"}
                </p>
                <p className="text-[10px] text-[var(--cw-text-secondary)]">
                  {selectedDevice.nominal_charge_capacity_mah
                    ? `Nominal max: ${selectedDevice.nominal_charge_capacity_mah} mAh`
                    : "Raw hardware capacity"}
                </p>
              </div>

              <div className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 p-3.5">
                <span className="flex items-center gap-1.5 text-[10px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                  <Zap className="h-3.5 w-3.5 text-[var(--cw-warning)]" /> Charge Speed
                </span>
                <p className="mt-1.5 font-mono-num text-lg font-bold text-[var(--cw-text)]">
                  {isCharging ? formatRate(selectedDevice.last_charging_rate_pct_per_min) : "Idle"}
                </p>
                <p className="text-[10px] text-[var(--cw-text-secondary)]">
                  {selectedDevice.last_power_watts !== null ? `Instant power: ${selectedDevice.last_power_watts.toFixed(2)} W` : "—"}
                </p>
              </div>
            </div>
          </Card>
        </>
      )}
    </div>
  );
}
