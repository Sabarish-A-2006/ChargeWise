import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpDown, Download, History, Search } from "lucide-react";
import { useLive } from "../contexts/LiveContext";
import { apiFetch, downloadCsv } from "../lib/api";
import { formatDateTime, formatDuration, formatRate } from "../lib/format";
import type { ChargingSession, Device, PaginatedResponse } from "../lib/types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card } from "../components/ui/Card";
import { EmptyState, Skeleton } from "../components/ui/Feedback";
import { Input, Select } from "../components/ui/Input";

export function HistoryPage() {
  const { pushToast } = useLive();
  const [search, setSearch] = useState("");
  const [deviceId, setDeviceId] = useState("");
  const [status, setStatus] = useState("all");
  const [sortBy, setSortBy] = useState("started_at");
  const [sortDir, setSortDir] = useState<"asc" | "desc">("desc");
  const [page, setPage] = useState(1);

  const { data: devices = [] } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const params = new URLSearchParams({
    page: String(page),
    page_size: "12",
    sort_by: sortBy,
    sort_dir: sortDir,
  });
  if (search.trim()) params.set("search", search.trim());
  if (deviceId) params.set("device_id", deviceId);
  if (status !== "all") params.set("status", status);

  const { data, isLoading } = useQuery({
    queryKey: ["charging-sessions", params.toString()],
    queryFn: () => apiFetch<PaginatedResponse<ChargingSession>>(`/api/charging-sessions?${params.toString()}`),
  });

  const toggleSort = (col: string) => {
    if (sortBy === col) {
      setSortDir((d) => (d === "asc" ? "desc" : "asc"));
    } else {
      setSortBy(col);
      setSortDir("desc");
    }
    setPage(1);
  };

  const handleExport = async () => {
    try {
      const qs = deviceId ? `?device_id=${encodeURIComponent(deviceId)}` : "";
      await downloadCsv(`/api/charging-sessions/export${qs}`, "chargewise_charging_sessions.csv");
      pushToast("CSV exported", "Downloaded charging session history.", "success");
    } catch (err) {
      pushToast("Export failed", err instanceof Error ? err.message : "Error", "danger");
    }
  };

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Charging History</h1>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Searchable, filterable, sortable log of every charging session across your devices.
          </p>
        </div>
        <Button className="w-full sm:w-auto" variant="secondary" onClick={handleExport}>
          <Download className="h-4 w-4" /> Export CSV
        </Button>
      </div>

      {/* Filters */}
      <Card className="p-4">
        <div className="grid gap-3 md:grid-cols-3">
          <div className="relative">
            <Input
              placeholder="Search device name..."
              value={search}
              onChange={(e) => {
                setSearch(e.target.value);
                setPage(1);
              }}
              className="pl-9"
            />
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--cw-text-secondary)]" />
          </div>
          <Select value={deviceId} onChange={(e) => { setDeviceId(e.target.value); setPage(1); }}>
            <option value="">All Devices</option>
            {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </Select>
          <Select value={status} onChange={(e) => { setStatus(e.target.value); setPage(1); }}>
            <option value="all">All Statuses</option>
            <option value="active">Active</option>
            <option value="completed">Completed</option>
            <option value="unplugged">Unplugged Early</option>
          </Select>
        </div>
      </Card>

      {/* Table */}
      <Card className="p-0 overflow-hidden">
        {isLoading ? (
          <div className="p-6 space-y-3">
            {Array.from({ length: 6 }).map((_, i) => <Skeleton key={i} className="h-10" />)}
          </div>
        ) : !data || data.items.length === 0 ? (
          <div className="p-8">
            <EmptyState
              icon={<History className="h-6 w-6" />}
              title="No real charging sessions recorded yet"
              description="Keep your connected device running while plugged in to record genuine start/end percentages, charging duration, and average speed."
            />
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-[var(--cw-bg-secondary)]/80 text-[var(--cw-text-secondary)]">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Device</th>
                    <th className="px-4 py-3 font-semibold">
                      <button onClick={() => toggleSort("started_at")} className="inline-flex items-center gap-1 hover:text-[var(--cw-text)] cursor-pointer">
                        Start Time <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">End Time</th>
                    <th className="px-4 py-3 font-semibold">
                      <button onClick={() => toggleSort("start_percentage")} className="inline-flex items-center gap-1 hover:text-[var(--cw-text)] cursor-pointer">
                        Charge Δ <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">
                      <button onClick={() => toggleSort("duration_minutes")} className="inline-flex items-center gap-1 hover:text-[var(--cw-text)] cursor-pointer">
                        Duration <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">
                      <button onClick={() => toggleSort("avg_charging_rate_pct_per_min")} className="inline-flex items-center gap-1 hover:text-[var(--cw-text)] cursor-pointer">
                        Avg Speed <ArrowUpDown className="h-3 w-3" />
                      </button>
                    </th>
                    <th className="px-4 py-3 font-semibold">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[var(--cw-border)]">
                  {data.items.map((s) => (
                    <tr key={s.id} className="hover:bg-[var(--cw-bg-secondary)]/45 transition">
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <span className="font-semibold text-[var(--cw-text)]">{s.device_name || "Device"}</span>
                          {s.is_overnight && <Badge tone="warning">Night</Badge>}
                        </div>
                      </td>
                      <td className="px-4 py-3 font-mono-num text-[var(--cw-text-secondary)]">{formatDateTime(s.started_at)}</td>
                      <td className="px-4 py-3 font-mono-num text-[var(--cw-text-secondary)]">{formatDateTime(s.ended_at)}</td>
                      <td className="px-4 py-3 font-mono-num text-[var(--cw-text)]">
                        {Math.round(s.start_percentage)}% → {s.end_percentage !== null ? `${Math.round(s.end_percentage)}%` : "…"}
                      </td>
                      <td className="px-4 py-3 font-mono-num text-[var(--cw-text)]">{formatDuration(s.duration_minutes)}</td>
                      <td className="px-4 py-3 font-mono-num text-[var(--cw-text-secondary)]">{formatRate(s.avg_charging_rate_pct_per_min)}</td>
                      <td className="px-4 py-3">
                        <Badge
                          tone={s.status === "completed" ? "accent" : s.status === "active" ? "teal" : "neutral"}
                          pulse={s.status === "active"}
                        >
                          {s.status}
                        </Badge>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-[var(--cw-border)] px-4 py-3 text-xs text-[var(--cw-text-secondary)]">
              <span>
                Showing page <strong className="text-[var(--cw-text)]">{data.page}</strong> of{" "}
                <strong className="text-[var(--cw-text)]">{Math.max(1, data.total_pages)}</strong> ({data.total} sessions)
              </span>
              <div className="flex gap-2">
                <Button size="sm" variant="secondary" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>
                  Previous
                </Button>
                <Button size="sm" variant="secondary" disabled={page >= data.total_pages} onClick={() => setPage((p) => p + 1)}>
                  Next
                </Button>
              </div>
            </div>
          </>
        )}
      </Card>
    </div>
  );
}
