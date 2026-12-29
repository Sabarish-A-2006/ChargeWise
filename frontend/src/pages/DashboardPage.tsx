import { Link, useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Activity,
  ArrowRight,
  Bell,
  Clock,
  Laptop,
  Lightbulb,
  PlugZap,
  Sparkles,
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
import { useAuth } from "../contexts/AuthContext";
import { useLive } from "../contexts/LiveContext";
import { apiFetch, CAN_READ_LOCAL_HOST_BATTERY } from "../lib/api";
import { formatDuration, formatRelativeTime } from "../lib/format";
import type {
  Device,
  NotificationItem,
  OverviewMetrics,
  Recommendation,
  TrendsResponse,
} from "../lib/types";
import { DeviceCard } from "../components/battery/DeviceCard";
import { Badge, ConnectionBadge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, Skeleton } from "../components/ui/Feedback";

export function DashboardPage() {
  const { user } = useAuth();
  const { pushToast } = useLive();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const { data: overview, isLoading: loadingOverview } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => apiFetch<OverviewMetrics>("/api/analytics/overview"),
  });

  const { data: devices = [], isLoading: loadingDevices } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const { data: trends } = useQuery({
    queryKey: ["analytics-trends", "daily", 7],
    queryFn: () => apiFetch<TrendsResponse>("/api/analytics/trends?granularity=daily&days=7"),
  });

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications", "recent"],
    queryFn: () => apiFetch<NotificationItem[]>("/api/notifications?limit=5"),
  });

  const { data: recs = [] } = useQuery({
    queryKey: ["recommendations"],
    queryFn: () => apiFetch<Recommendation[]>("/api/recommendations"),
  });

  const connectLocalMutation = useMutation({
    mutationFn: () => apiFetch<Device>("/api/devices/connect-local", { method: "POST" }),
    onSuccess: (dev) => {
      queryClient.invalidateQueries();
      pushToast("Device connected", `Streaming real telemetry from ${dev.name}.`, "success");
    },
    onError: (err) => pushToast("Unable to connect device", err instanceof Error ? err.message : "Error", "danger"),
  });

  const firstName = user?.full_name.split(" ")[0] || "there";
  const chargingDevices = devices.filter((d) => d.last_is_charging);

  const kpis = [
    {
      label: "Total Devices",
      value: overview?.total_devices ?? 0,
      sub: overview ? `${overview.live_devices} live` : "—",
      icon: Laptop,
    },
    {
      label: "Charging Now",
      value: overview?.charging_devices ?? 0,
      sub: `${overview?.fully_charged_devices ?? 0} at target`,
      icon: Zap,
    },
    {
      label: "Avg. Duration",
      value: formatDuration(overview?.avg_charging_duration_minutes),
      sub: `${overview?.total_charging_sessions ?? 0} real sessions`,
      icon: Clock,
    },
    {
      label: "Habit Score",
      value: overview && overview.total_charging_sessions > 0 ? `${overview.charging_habit_score}/100` : "—",
      sub: overview && overview.total_charging_sessions > 0 ? `${overview.overnight_percentage.toFixed(0)}% overnight` : "Log sessions to score",
      icon: Sparkles,
    },
  ];

  return (
    <div className="space-y-6">
      {/* Header Row */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-display text-2xl font-bold tracking-tight text-[var(--cw-text)] sm:text-3xl">
              Welcome back, {firstName}
            </h1>
            {devices.some((device) => device.last_seen_at) && <Badge tone="accent" pulse>REAL TELEMETRY</Badge>}
          </div>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Accurate live battery status, health metrics, and real session insights for your connected devices.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2.5">
          {!devices.some((d) => d.is_local_host) && (CAN_READ_LOCAL_HOST_BATTERY ? (
            <Button variant="secondary" onClick={() => connectLocalMutation.mutate()} loading={connectLocalMutation.isPending}>
              <PlugZap className="h-4 w-4" /> Connect This Device
            </Button>
          ) : (
            <Link to="/devices?setup=agent">
              <Button variant="secondary"><PlugZap className="h-4 w-4" /> Set Up Mac Agent</Button>
            </Link>
          ))}
          <Link to="/devices">
            <Button>
              Manage Devices <ArrowRight className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {loadingOverview
          ? Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-28" />)
          : kpis.map(({ label, value, sub, icon: Icon }) => (
              <Card key={label} className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-[var(--cw-text-secondary)]">{label}</p>
                  <p className="mt-2 font-mono-num text-2xl font-bold text-[var(--cw-text)]">{value}</p>
                  <p className="mt-1 text-[11px] text-[var(--cw-text-secondary)]">{sub}</p>
                </div>
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]">
                  <Icon className="h-5 w-5" />
                </div>
              </Card>
            ))}
      </div>

      {/* Weekly Activity + Upcoming Predictions */}
      <div className="grid gap-6 lg:grid-cols-12">
        <Card className="lg:col-span-7">
          <CardHeader
            title="Weekly Charging Activity"
            subtitle="Sessions and average duration over the last 7 days"
            action={
              <Link to="/analytics" className="text-xs font-semibold text-[var(--cw-accent)] hover:underline">
                Full analytics →
              </Link>
            }
          />
          <div className="h-64 w-full">
            {trends && trends.series.some((p) => p.sessions > 0) ? (
              <ResponsiveContainer width="100%" height="100%">
                <AreaChart data={trends.series}>
                  <defs>
                    <linearGradient id="cwAreaFill" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="5%" stopColor="var(--cw-accent)" stopOpacity={0.35} />
                      <stop offset="95%" stopColor="var(--cw-accent)" stopOpacity={0} />
                    </linearGradient>
                  </defs>
                  <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" vertical={false} />
                  <XAxis dataKey="label" stroke="var(--cw-text-secondary)" fontSize={11} tickLine={false} axisLine={false} />
                  <YAxis stroke="var(--cw-text-secondary)" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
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
                    dataKey="sessions"
                    name="Sessions"
                    stroke="var(--cw-accent)"
                    strokeWidth={2.5}
                    fillOpacity={1}
                    fill="url(#cwAreaFill)"
                  />
                </AreaChart>
              </ResponsiveContainer>
            ) : (
              <div className="flex h-full items-center justify-center rounded-xl border border-dashed border-[var(--cw-border-strong)] text-xs text-[var(--cw-text-secondary)]">
                No charging activity recorded in the last 7 days.
              </div>
            )}
          </div>
        </Card>

        <Card className="lg:col-span-5">
          <CardHeader
            title="Upcoming Completions"
            subtitle="Live ML predictions for actively charging devices"
            action={
              <Link to="/predictions" className="text-xs font-semibold text-[var(--cw-accent)] hover:underline">
                ML Engine →
              </Link>
            }
          />
          {chargingDevices.length === 0 ? (
            <div className="flex h-64 flex-col items-center justify-center gap-2 rounded-xl border border-dashed border-[var(--cw-border-strong)] text-center px-4">
              <Activity className="h-6 w-6 text-[var(--cw-text-secondary)]" />
              <p className="text-sm font-medium text-[var(--cw-text)]">No active charging sessions</p>
              <p className="text-xs text-[var(--cw-text-secondary)]">
                Plug in a connected device to track live charging completion ETAs.
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {chargingDevices.slice(0, 4).map((d) => (
                <div
                  key={d.id}
                  onClick={() => navigate(`/monitor?device=${d.id}`)}
                  className="flex cursor-pointer items-center justify-between gap-3 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 p-3.5 hover:border-[var(--cw-accent)]/40 transition"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <p className="truncate text-sm font-semibold text-[var(--cw-text)]">{d.name}</p>
                      <ConnectionBadge status={d.connection_status} />
                    </div>
                    <p className="mt-0.5 text-xs text-[var(--cw-text-secondary)]">
                      {d.last_battery_percentage?.toFixed(0)}% → {d.target_percentage}% target
                    </p>
                  </div>
                  <div className="text-right shrink-0">
                    <p className="font-mono-num text-sm font-bold text-[var(--cw-accent)]">
                      {d.latest_prediction_eta_minutes ? formatDuration(d.latest_prediction_eta_minutes) : "—"}
                    </p>
                    <p className="text-[10px] text-[var(--cw-text-secondary)]">
                      {d.latest_prediction_confidence ? `${Math.round(d.latest_prediction_confidence * 100)}% conf.` : "estimating"}
                    </p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>

      {/* Devices Grid */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-[var(--cw-text)]">Your Devices</h2>
          <Link to="/devices" className="text-xs font-semibold text-[var(--cw-accent)] hover:underline">
            View all →
          </Link>
        </div>
        {loadingDevices ? (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {Array.from({ length: 3 }).map((_, i) => <Skeleton key={i} className="h-44" />)}
          </div>
        ) : devices.length === 0 ? (
          <EmptyState
            icon={<Laptop className="h-6 w-6" />}
            title="No devices connected yet"
            description={CAN_READ_LOCAL_HOST_BATTERY
              ? "Connect this computer directly to read real hardware battery metrics immediately, or register a remote device with the Python agent."
              : "Vercel cannot read your Mac's battery directly. Register this Mac and run the Python agent here to send real battery readings to ChargeWise."}
            action={
              <div className="flex flex-wrap justify-center gap-2.5">
                {CAN_READ_LOCAL_HOST_BATTERY ? (
                  <Button onClick={() => connectLocalMutation.mutate()} loading={connectLocalMutation.isPending}>
                    <PlugZap className="h-4 w-4" /> Connect This Device
                  </Button>
                ) : (
                  <Link to="/devices?setup=agent"><Button><PlugZap className="h-4 w-4" /> Set Up Mac Agent</Button></Link>
                )}
                <Link to="/devices">
                  <Button variant="secondary">Register Remote Device</Button>
                </Link>
              </div>
            }
          />
        ) : (
          <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
            {devices.slice(0, 6).map((d) => (
              <DeviceCard key={d.id} device={d} onClick={() => navigate(`/monitor?device=${d.id}`)} />
            ))}
          </div>
        )}
      </section>

      {/* Bottom Split: Insights + Notifications */}
      <div className="grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="Charging Behaviour Insights"
            subtitle="Evidence-backed observations from recorded sessions"
            action={
              <Link to="/recommendations" className="text-xs font-semibold text-[var(--cw-accent)] hover:underline">
                All insights →
              </Link>
            }
          />
          {recs.length === 0 ? (
            <p className="text-xs text-[var(--cw-text-secondary)]">Insights appear once charging sessions are recorded.</p>
          ) : (
            <div className="space-y-3">
              {recs.slice(0, 3).map((r) => (
                <div key={r.id} className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/55 p-3.5">
                  <div className="flex items-start gap-2.5">
                    <Lightbulb className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-warning)]" />
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <p className="text-sm font-semibold text-[var(--cw-text)]">{r.title}</p>
                      </div>
                      <p className="mt-1 text-xs leading-relaxed text-[var(--cw-text-secondary)]">{r.message}</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card>
          <CardHeader
            title="Recent Notifications"
            subtitle="Alerts and alarms dispatched by the backend scheduler"
            action={
              <Link to="/notifications" className="text-xs font-semibold text-[var(--cw-accent)] hover:underline">
                Alarm Center →
              </Link>
            }
          />
          {notifications.length === 0 ? (
            <p className="text-xs text-[var(--cw-text-secondary)]">No notifications yet. Test an alarm in the Alarm Center.</p>
          ) : (
            <div className="space-y-2.5">
              {notifications.slice(0, 4).map((n) => (
                <div key={n.id} className="flex items-start gap-3 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/55 p-3">
                  <Bell className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent-2)]" />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <p className="truncate text-xs font-semibold text-[var(--cw-text)]">{n.title}</p>
                      <span className="shrink-0 text-[10px] text-[var(--cw-text-secondary)]">
                        {formatRelativeTime(n.created_at)}
                      </span>
                    </div>
                    <p className="mt-0.5 text-xs text-[var(--cw-text-secondary)] line-clamp-2">{n.message}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  );
}
