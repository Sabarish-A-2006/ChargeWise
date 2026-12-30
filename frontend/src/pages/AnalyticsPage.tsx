import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, CalendarDays, Clock, Moon, Sparkles } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "../lib/api";
import { formatDuration } from "../lib/format";
import type { Device, OverviewMetrics, TrendsResponse, WeeklyReport } from "../lib/types";
import { Card, CardHeader } from "../components/ui/Card";
import { Select } from "../components/ui/Input";
import { EmptyState, Skeleton } from "../components/ui/Feedback";

const HEAT_COLORS = [
  "var(--cw-bg-secondary)",
  "rgba(54, 214, 181, 0.28)",
  "rgba(54, 214, 181, 0.52)",
  "rgba(163, 255, 104, 0.65)",
  "var(--cw-accent)",
];

const PIE_COLORS = ["#A3FF68", "#36D6B5", "#FFB84D", "#60A5FA", "#FF5D70"];

export function AnalyticsPage() {
  const [granularity, setGranularity] = useState<"daily" | "weekly" | "monthly">("daily");
  const [days, setDays] = useState<number>(30);
  const [deviceId, setDeviceId] = useState<string>("");

  const { data: devices = [] } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const ovQs = deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : "";
  const { data: overview } = useQuery({
    queryKey: ["analytics-overview", deviceId],
    queryFn: () => apiFetch<OverviewMetrics>(`/api/analytics/overview${ovQs}`),
  });

  const trQs = `granularity=${granularity}&days=${days}${deviceId ? `&device_id=${encodeURIComponent(deviceId)}` : ""}`;
  const { data: trends, isLoading } = useQuery({
    queryKey: ["analytics-trends", trQs],
    queryFn: () => apiFetch<TrendsResponse>(`/api/analytics/trends?${trQs}`),
  });

  const { data: weekly } = useQuery({
    queryKey: ["analytics-weekly-report"],
    queryFn: () => apiFetch<WeeklyReport>("/api/analytics/weekly-report"),
  });

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Analytics &amp; Insights</h1>
          </div>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Daily, weekly, and monthly charging activity, overnight frequency, device comparisons, and calendar heatmap.
          </p>
        </div>

        <div className="grid w-full grid-cols-1 gap-2 sm:flex sm:w-auto sm:flex-wrap sm:items-center sm:gap-2.5">
          <Select value={deviceId} onChange={(e) => setDeviceId(e.target.value)}>
            <option value="">All Devices</option>
            {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
          <Select value={granularity} onChange={(e) => setGranularity(e.target.value as "daily" | "weekly" | "monthly")}>
            <option value="daily">Daily</option>
            <option value="weekly">Weekly</option>
            <option value="monthly">Monthly</option>
          </Select>
          <Select value={String(days)} onChange={(e) => setDays(Number(e.target.value))}>
            <option value="14">Last 14 days</option>
            <option value="30">Last 30 days</option>
            <option value="90">Last 90 days</option>
          </Select>
        </div>
      </div>

      {/* Key Metrics */}
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <Card className="p-4">
          <span className="text-xs text-[var(--cw-text-secondary)] flex items-center gap-1.5">
            <Clock className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Avg Duration
          </span>
          <p className="mt-2 font-mono-num text-2xl font-bold text-[var(--cw-text)]">
            {formatDuration(overview?.avg_charging_duration_minutes)}
          </p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-[var(--cw-text-secondary)] flex items-center gap-1.5">
            <Moon className="h-3.5 w-3.5 text-[var(--cw-warning)]" /> Overnight Frequency
          </span>
          <p className="mt-2 font-mono-num text-2xl font-bold text-[var(--cw-text)]">
            {overview ? `${overview.overnight_percentage.toFixed(0)}%` : "0%"}
          </p>
          <p className="text-[11px] text-[var(--cw-text-secondary)]">{overview?.overnight_sessions ?? 0} sessions</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-[var(--cw-text-secondary)] flex items-center gap-1.5">
            <CalendarDays className="h-3.5 w-3.5 text-[var(--cw-accent-2)]" /> Post-Target Plugged
          </span>
          <p className="mt-2 font-mono-num text-2xl font-bold text-[var(--cw-text)]">
            {formatDuration(overview?.avg_plugged_after_target_minutes)}
          </p>
          <p className="text-[11px] text-[var(--cw-text-secondary)]">avg per session</p>
        </Card>
        <Card className="p-4">
          <span className="text-xs text-[var(--cw-text-secondary)] flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-[var(--cw-accent)]" /> Habit Score
          </span>
          <p className="mt-2 font-mono-num text-2xl font-bold text-[var(--cw-accent)]">
            {overview?.charging_habit_score ?? 0}<span className="text-sm text-[var(--cw-text-secondary)]">/100</span>
          </p>
        </Card>
      </div>

      {isLoading ? (
        <Skeleton className="h-80" />
      ) : !trends || (overview?.total_charging_sessions ?? 0) === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-6 w-6" />}
          title="No real session analytics yet"
          description="Keep your connected device running across charging cycles to populate real duration charts, overnight frequency, and your weekly report."
        />
      ) : (
        <>
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-8">
              <CardHeader
                title="Charging Activity & Overnight Sessions"
                subtitle={`${granularity.charAt(0).toUpperCase() + granularity.slice(1)} breakdown over ${days} days`}
              />
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={trends.series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" vertical={false} />
                    <XAxis dataKey="label" stroke="var(--cw-text-secondary)" fontSize={10} tickLine={false} axisLine={false} />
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
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    <Bar dataKey="sessions" name="Total Sessions" fill="var(--cw-accent-2)" radius={[5, 5, 0, 0]} />
                    <Bar dataKey="overnight_sessions" name="Overnight" fill="var(--cw-warning)" radius={[5, 5, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card className="lg:col-span-4">
              <CardHeader title="Session Duration Distribution" subtitle="Counts by length bucket" />
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={trends.duration_distribution.filter((b) => b.count > 0)}
                      dataKey="count"
                      nameKey="label"
                      innerRadius={52}
                      outerRadius={88}
                      paddingAngle={3}
                    >
                      {trends.duration_distribution.filter((b) => b.count > 0).map((_, idx) => (
                        <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--cw-card)",
                        borderColor: "var(--cw-border-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        color: "var(--cw-text)",
                      }}
                    />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                  </PieChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader
                title="Estimated Plugged-In After Target"
                subtitle="Average unattended minutes after hitting target %"
              />
              <div className="h-56 sm:h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={trends.series}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" vertical={false} />
                    <XAxis dataKey="label" stroke="var(--cw-text-secondary)" fontSize={10} tickLine={false} axisLine={false} />
                    <YAxis stroke="var(--cw-text-secondary)" fontSize={11} tickLine={false} axisLine={false} unit="m" />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--cw-card)",
                        borderColor: "var(--cw-border-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        color: "var(--cw-text)",
                      }}
                    />
                    <Line
                      type="monotone"
                      dataKey="avg_plugged_after_target_minutes"
                      name="Avg Overplug (min)"
                      stroke="var(--cw-accent)"
                      strokeWidth={2.5}
                      dot={{ r: 3 }}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <CardHeader title="Time-of-Day Pattern" subtitle="When charging sessions typically begin" />
              <div className="h-56 sm:h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={trends.hour_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" vertical={false} />
                    <XAxis dataKey="label" stroke="var(--cw-text-secondary)" fontSize={10} tickLine={false} axisLine={false} />
                    <YAxis stroke="var(--cw-text-secondary)" fontSize={11} tickLine={false} axisLine={false} allowDecimals={false} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--cw-card)",
                        borderColor: "var(--cw-border-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        color: "var(--cw-text)",
                      }}
                    />
                    <Bar dataKey="count" name="Sessions" fill="var(--cw-accent)" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {/* Calendar-Style Heatmap */}
          <Card>
            <CardHeader
              title="Charging Activity Calendar (Last 12 Weeks)"
              subtitle="Darker emerald/lime tiles indicate more sessions logged on that day"
            />
            <div className="grid grid-cols-12 sm:grid-cols-14 md:grid-cols-21 gap-1.5">
              {trends.calendar_heatmap.map((day) => (
                <div
                  key={day.date}
                  title={`${day.date}: ${day.sessions} session(s), ${day.overnight_sessions} overnight, ${day.total_duration_minutes} min`}
                  className="aspect-square rounded-md border border-[var(--cw-border)] transition hover:scale-110"
                  style={{ backgroundColor: HEAT_COLORS[day.intensity] || HEAT_COLORS[0] }}
                />
              ))}
            </div>
            <div className="mt-3 flex items-center justify-end gap-1.5 text-[10px] text-[var(--cw-text-secondary)]">
              <span>Less</span>
              {HEAT_COLORS.map((c, idx) => (
                <span key={idx} className="h-3 w-3 rounded-sm border border-[var(--cw-border)]" style={{ backgroundColor: c }} />
              ))}
              <span>More</span>
            </div>
          </Card>

          {/* Device Comparison + Weekly Report */}
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader title="Device Comparison" subtitle="Per-device charging speed and overnight patterns" />
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[var(--cw-border)] text-[var(--cw-text-secondary)]">
                      <th className="py-2 pr-3 font-medium">Device</th>
                      <th className="py-2 px-2 font-medium">Sessions</th>
                      <th className="py-2 px-2 font-medium">Avg Dur.</th>
                      <th className="py-2 px-2 font-medium">Avg Speed</th>
                      <th className="py-2 px-2 font-medium">Overnight</th>
                      <th className="py-2 pl-2 font-medium">Post-Target</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--cw-border)]">
                    {trends.device_comparison.map((d) => (
                      <tr key={d.device_id}>
                        <td className="py-2.5 pr-3 font-semibold text-[var(--cw-text)]">
                          {d.device_name}
                        </td>
                        <td className="py-2.5 px-2 font-mono-num">{d.sessions_count}</td>
                        <td className="py-2.5 px-2 font-mono-num">{formatDuration(d.avg_duration_minutes)}</td>
                        <td className="py-2.5 px-2 font-mono-num">{d.avg_charging_rate.toFixed(2)}%/m</td>
                        <td className="py-2.5 px-2 font-mono-num">{d.overnight_percentage.toFixed(0)}%</td>
                        <td className="py-2.5 pl-2 font-mono-num">{formatDuration(d.avg_plugged_after_target_minutes)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>

            {weekly && (
              <Card className="lg:col-span-5">
                <CardHeader
                  title="Weekly Charging Report"
                  subtitle={`Score ${weekly.habit_score}/100 · ${weekly.sessions_this_week} sessions this week`}
                />
                <ul className="space-y-2.5 text-xs text-[var(--cw-text)]">
                  {weekly.highlights.map((h, i) => (
                    <li key={i} className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/65 px-3.5 py-2.5 leading-relaxed">
                      {h}
                    </li>
                  ))}
                </ul>
              </Card>
            )}
          </div>
        </>
      )}
    </div>
  );
}
