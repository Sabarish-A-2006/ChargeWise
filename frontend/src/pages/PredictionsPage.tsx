import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Brain,
  CheckCircle2,
  Clock,
  Gauge,
  Info,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useLive } from "../contexts/LiveContext";
import { apiFetch } from "../lib/api";
import { formatDateTime, formatDuration } from "../lib/format";
import type { Device, ModelInfo, Prediction } from "../lib/types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Select } from "../components/ui/Input";
import { Skeleton } from "../components/ui/Feedback";

export function PredictionsPage() {
  const { pushToast } = useLive();
  const queryClient = useQueryClient();
  const [selectedDeviceId, setSelectedDeviceId] = useState<string>("");
  const [targetOverride, setTargetOverride] = useState<number>(80);

  const { data: devices = [] } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const activeId = selectedDeviceId || devices[0]?.id || "";
  const activeDevice = devices.find((d) => d.id === activeId);

  const { data: modelInfo, isLoading: loadingModel } = useQuery({
    queryKey: ["ml-model-info"],
    queryFn: () => apiFetch<ModelInfo>("/api/predictions/model/info"),
  });

  const { data: latestPred } = useQuery({
    queryKey: ["prediction-latest", activeId],
    queryFn: () => apiFetch<Prediction | null>(`/api/predictions/${activeId}/latest`),
    enabled: Boolean(activeId),
  });

  const runPredMutation = useMutation({
    mutationFn: () =>
      apiFetch<Prediction>(`/api/predictions/${activeId}`, {
        method: "POST",
        body: JSON.stringify({ target_percentage: targetOverride }),
      }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["prediction-latest", activeId] });
      queryClient.invalidateQueries({ queryKey: ["devices"] });
      pushToast("Prediction updated", "Computed fresh estimate from live device telemetry.", "success");
    },
    onError: (err) => pushToast("Prediction failed", err instanceof Error ? err.message : "Error", "danger"),
  });

  const trainMutation = useMutation({
    mutationFn: () => apiFetch<ModelInfo>("/api/predictions/model/train", { method: "POST" }),
    onSuccess: (info) => {
      queryClient.setQueryData(["ml-model-info"], info);
      pushToast("Model trained", `Selected ${info.selected_model} on real recorded sessions.`, "success");
    },
    onError: (err) => pushToast("Cannot train yet", err instanceof Error ? err.message : "Need more real sessions", "warning"),
  });

  const importanceData = modelInfo?.trained
    ? Object.entries(modelInfo.feature_importances)
        .slice(0, 8)
        .map(([feature, value]) => ({
          feature: feature.replace(/_/g, " "),
          importance: Number((value * 100).toFixed(1)),
        }))
    : [];

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">AI Charging Prediction</h1>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Live OS/rate estimates today, upgrading to a personalized ML ensemble trained exclusively on your real charging sessions.
          </p>
        </div>
        {modelInfo?.trained && modelInfo.selected_model ? (
          <Badge tone="accent">
            {modelInfo.selected_model} · v{modelInfo.model_version}
          </Badge>
        ) : (
          <Badge tone="teal">REAL-DATA ONLY</Badge>
        )}
      </div>

      {/* Interactive Prediction Runner */}
      <Card>
        <CardHeader
          title="Live Prediction Status"
          subtitle="Uses genuine connected device state, OS runtime/time-to-full, or your trained real-data ML model"
        />
        {devices.length === 0 ? (
          <p className="text-xs text-[var(--cw-text-secondary)]">
            Connect this device on the Dashboard or Devices page to view accurate predictions.
          </p>
        ) : (
          <div className="grid gap-6 lg:grid-cols-12 items-center">
            <div className="lg:col-span-4 space-y-4">
              <Select
                label="Select Device"
                value={activeId}
                onChange={(e) => {
                  const id = e.target.value;
                  setSelectedDeviceId(id);
                  const dev = devices.find((d) => d.id === id);
                  if (dev) setTargetOverride(dev.target_percentage);
                }}
              >
                {devices.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.name}
                  </option>
                ))}
              </Select>

              <div>
                <div className="mb-1.5 flex items-center justify-between text-xs">
                  <span className="font-medium text-[var(--cw-text-secondary)]">Target Percentage</span>
                  <span className="font-mono-num font-bold text-[var(--cw-accent)]">{targetOverride}%</span>
                </div>
                <input
                  type="range"
                  min={50}
                  max={100}
                  step={5}
                  value={targetOverride}
                  onChange={(e) => setTargetOverride(Number(e.target.value))}
                  className="w-full accent-[var(--cw-accent)]"
                />
              </div>

              <Button onClick={() => runPredMutation.mutate()} loading={runPredMutation.isPending} className="w-full">
                <RefreshCw className="h-4 w-4" /> Refresh Estimate
              </Button>
            </div>

            <div className="lg:col-span-8 rounded-2xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/75 p-5">
              {!latestPred ? (
                <p className="text-xs text-[var(--cw-text-secondary)]">
                  Click &ldquo;Refresh Estimate&rdquo; to evaluate {activeDevice?.name}.
                </p>
              ) : (
                <div className="space-y-4">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={latestPred.prediction_state === "charging" ? "accent" : "neutral"}>
                          {latestPred.prediction_state.replace(/_/g, " ").toUpperCase()}
                        </Badge>
                        <Badge tone="teal">{latestPred.model_name}</Badge>
                      </div>
                      <p className="mt-2 font-mono-num text-3xl font-bold text-[var(--cw-text)]">
                        {latestPred.prediction_state === "charging"
                          ? formatDuration(latestPred.estimated_remaining_minutes)
                          : latestPred.prediction_state === "disconnected" && activeDevice?.last_time_remaining_minutes
                            ? `${formatDuration(activeDevice.last_time_remaining_minutes)} left`
                            : "—"}
                      </p>
                      <p className="text-xs text-[var(--cw-text-secondary)]">
                        {latestPred.current_percentage.toFixed(0)}% battery
                        {latestPred.prediction_state === "charging" ? ` → ${latestPred.target_percentage}% target` : " (on battery power)"}
                        {latestPred.predicted_completion_at && latestPred.prediction_state === "charging"
                          ? ` · Ready ~${formatDateTime(latestPred.predicted_completion_at)}`
                          : ""}
                      </p>
                    </div>
                    <div className="grid grid-cols-2 gap-3 text-xs">
                      <div className="rounded-xl bg-[var(--cw-card)] p-3 border border-[var(--cw-border)]">
                        <span className="flex items-center gap-1 text-[10px] uppercase text-[var(--cw-text-secondary)]">
                          <Clock className="h-3 w-3" /> Range
                        </span>
                        <p className="mt-1 font-mono-num font-semibold text-[var(--cw-text)]">
                          {latestPred.prediction_state === "charging"
                            ? `${Math.round(latestPred.interval_low_minutes)}–${Math.round(latestPred.interval_high_minutes)} min`
                            : "N/A"}
                        </p>
                      </div>
                      <div className="rounded-xl bg-[var(--cw-card)] p-3 border border-[var(--cw-border)]">
                        <span className="flex items-center gap-1 text-[10px] uppercase text-[var(--cw-text-secondary)]">
                          <Gauge className="h-3 w-3" /> Confidence
                        </span>
                        <p className="mt-1 font-mono-num font-semibold text-[var(--cw-accent)]">
                          {latestPred.confidence_score > 0 ? `${Math.round(latestPred.confidence_score * 100)}%` : "—"}
                        </p>
                      </div>
                    </div>
                  </div>

                  {latestPred.explanation && (
                    <p className="flex items-start gap-2 text-xs leading-relaxed text-[var(--cw-text-secondary)]">
                      <Sparkles className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[var(--cw-accent-2)]" />
                      {latestPred.explanation}
                    </p>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </Card>

      {/* Real-Data ML Pipeline Status / Benchmarks */}
      {loadingModel ? (
        <Skeleton className="h-64" />
      ) : modelInfo?.trained ? (
        <>
          <div className="grid gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-7">
              <CardHeader
                title="Real-Data Model Benchmark"
                subtitle={`${modelInfo.split_strategy} · ${modelInfo.train_rows} train / ${modelInfo.test_rows} test real observations`}
                action={
                  <Button size="sm" variant="secondary" onClick={() => trainMutation.mutate()} loading={trainMutation.isPending}>
                    Retrain Model
                  </Button>
                }
              />
              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-[var(--cw-border)] text-[var(--cw-text-secondary)]">
                      <th className="py-2.5 pr-3 font-medium">Model</th>
                      <th className="py-2.5 px-3 font-medium">MAE (min)</th>
                      <th className="py-2.5 px-3 font-medium">RMSE (min)</th>
                      <th className="py-2.5 px-3 font-medium">R²</th>
                      <th className="py-2.5 pl-3 font-medium">Size</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[var(--cw-border)]">
                    {modelInfo.comparisons.map((c) => {
                      const selected = c.model_name === modelInfo.selected_model;
                      return (
                        <tr key={c.model_name} className={selected ? "bg-[var(--cw-accent-soft)]/50" : ""}>
                          <td className="py-3 pr-3 font-semibold text-[var(--cw-text)] flex items-center gap-2">
                            {selected && <CheckCircle2 className="h-3.5 w-3.5 text-[var(--cw-accent)] shrink-0" />}
                            {c.model_name}
                          </td>
                          <td className="py-3 px-3 font-mono-num text-[var(--cw-text)]">{c.mae.toFixed(2)}</td>
                          <td className="py-3 px-3 font-mono-num font-semibold text-[var(--cw-text)]">{c.rmse.toFixed(2)}</td>
                          <td className="py-3 px-3 font-mono-num text-[var(--cw-accent-2)]">{c.r2.toFixed(3)}</td>
                          <td className="py-3 pl-3 font-mono-num text-[var(--cw-text-secondary)]">
                            {c.model_size_kb ? `${c.model_size_kb.toFixed(0)} KB` : "—"}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </Card>

            <Card className="lg:col-span-5">
              <CardHeader title="RMSE Comparison" subtitle="Lower is better on real test data" />
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={modelInfo.comparisons} layout="vertical" margin={{ left: 10, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" horizontal={false} />
                    <XAxis type="number" stroke="var(--cw-text-secondary)" fontSize={11} />
                    <YAxis
                      type="category"
                      dataKey="model_name"
                      width={130}
                      stroke="var(--cw-text-secondary)"
                      fontSize={10}
                      tickFormatter={(v: string) => v.replace(" Regressor", "").replace("Baseline ", "")}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--cw-card)",
                        borderColor: "var(--cw-border-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        color: "var(--cw-text)",
                      }}
                    />
                    <Bar dataKey="rmse" name="RMSE (min)" radius={[0, 6, 6, 0]}>
                      {modelInfo.comparisons.map((entry) => (
                        <Cell
                          key={entry.model_name}
                          fill={entry.model_name === modelInfo.selected_model ? "var(--cw-accent)" : "var(--cw-accent-2)"}
                          fillOpacity={entry.model_name === modelInfo.selected_model ? 1 : 0.45}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          </div>

          {importanceData.length > 0 && (
            <Card>
              <CardHeader title="Feature Importances" subtitle="Derived strictly from your real charging sessions" />
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={importanceData} layout="vertical" margin={{ left: 20, right: 16 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="var(--cw-border)" horizontal={false} />
                    <XAxis type="number" stroke="var(--cw-text-secondary)" fontSize={11} unit="%" />
                    <YAxis type="category" dataKey="feature" width={135} stroke="var(--cw-text-secondary)" fontSize={10} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "var(--cw-card)",
                        borderColor: "var(--cw-border-strong)",
                        borderRadius: "10px",
                        fontSize: "12px",
                        color: "var(--cw-text)",
                      }}
                    />
                    <Bar dataKey="importance" name="Importance %" fill="var(--cw-accent-2)" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>
          )}
        </>
      ) : (
        <Card className="space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="flex items-start gap-3">
              <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[var(--cw-accent-2)]/15 text-[var(--cw-accent-2)]">
                <Brain className="h-5 w-5" />
              </div>
              <div>
                <h3 className="font-display text-base font-semibold text-[var(--cw-text)]">
                  Collecting Real Charging Sessions for ML Training
                </h3>
                <p className="mt-1 max-w-2xl text-xs leading-relaxed text-[var(--cw-text-secondary)]">
                  {modelInfo?.data_disclaimer}
                </p>
              </div>
            </div>
            <Button
              size="sm"
              variant="secondary"
              disabled={(modelInfo?.completed_sessions_available ?? 0) < (modelInfo?.min_sessions_required ?? 5)}
              onClick={() => trainMutation.mutate()}
              loading={trainMutation.isPending}
            >
              Train on Real Sessions
            </Button>
          </div>

          <div className="space-y-1.5">
            <div className="flex justify-between text-xs font-mono-num">
              <span className="text-[var(--cw-text-secondary)]">Real completed sessions recorded</span>
              <span className="font-semibold text-[var(--cw-accent)]">
                {modelInfo?.completed_sessions_available ?? 0} / {modelInfo?.min_sessions_required ?? 5}
              </span>
            </div>
            <div className="h-2.5 rounded-full bg-[var(--cw-bg-secondary)] overflow-hidden">
              <div
                className="h-full rounded-full transition-all"
                style={{
                  width: `${Math.min(100, ((modelInfo?.completed_sessions_available ?? 0) / (modelInfo?.min_sessions_required ?? 5)) * 100)}%`,
                  background: "linear-gradient(90deg, var(--cw-accent-2), var(--cw-accent))",
                }}
              />
            </div>
          </div>

          <div className="flex items-start gap-2 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/60 p-3 text-xs text-[var(--cw-text-secondary)]">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent-2)]" />
            <span>
              All synthetic/random training data has been removed. No fake MAE, RMSE, or R² scores are shown before real charging sessions are collected.
            </span>
          </div>
        </Card>
      )}
    </div>
  );
}
