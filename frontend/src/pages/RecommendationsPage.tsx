import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Lightbulb, RefreshCw, Sparkles } from "lucide-react";
import { useLive } from "../contexts/LiveContext";
import { apiFetch } from "../lib/api";
import type { OverviewMetrics, Recommendation } from "../lib/types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { EmptyState, Skeleton } from "../components/ui/Feedback";

export function RecommendationsPage() {
  const queryClient = useQueryClient();
  const { pushToast } = useLive();

  const { data: recs = [], isLoading } = useQuery({
    queryKey: ["recommendations"],
    queryFn: () => apiFetch<Recommendation[]>("/api/recommendations"),
  });

  const { data: overview } = useQuery({
    queryKey: ["analytics-overview"],
    queryFn: () => apiFetch<OverviewMetrics>("/api/analytics/overview"),
  });

  const refreshMutation = useMutation({
    mutationFn: () => apiFetch<Recommendation[]>("/api/recommendations/refresh", { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      pushToast("Insights refreshed", "Re-evaluated recommendations against your latest session data.", "success");
    },
  });

  const dismissMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/recommendations/${id}/dismiss`, { method: "PATCH" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["recommendations"] });
      pushToast("Recommendation dismissed", "It won't clutter your active insights.", "info");
    },
  });

  const breakdown = overview?.habit_score_breakdown;

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">AI Charging Recommendations</h1>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Personalized guidance grounded strictly in recorded charging statistics — no unsupported savings claims.
          </p>
        </div>
        <Button className="w-full sm:w-auto" variant="secondary" onClick={() => refreshMutation.mutate()} loading={refreshMutation.isPending}>
          <RefreshCw className="h-4 w-4" /> Refresh Insights
        </Button>
      </div>

      {/* Charging Habit Score Card */}
      {overview && overview.total_charging_sessions > 0 && breakdown && (
        <Card className="grid gap-6 lg:grid-cols-12 items-center">
          <div className="lg:col-span-4 flex items-center gap-4">
            <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-2xl border border-[var(--cw-accent)]/35 bg-[var(--cw-accent-soft)]">
              <span className="font-mono-num text-3xl font-bold text-[var(--cw-accent)]">
                {overview.charging_habit_score}
              </span>
            </div>
            <div>
              <p className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-[var(--cw-accent-2)]">
                <Sparkles className="h-3.5 w-3.5" /> Charging Habit Score
              </p>
              <p className="mt-1 text-xs text-[var(--cw-text-secondary)]">
                Computed from {overview.total_charging_sessions} recorded sessions.
              </p>
            </div>
          </div>
          <div className="lg:col-span-8 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            {[
              { label: "Unplug Timeliness", val: breakdown.unplug_timeliness },
              { label: "Overnight Avoidance", val: breakdown.overnight_avoidance },
              { label: "Target Discipline", val: breakdown.target_discipline },
              { label: "Consistency", val: breakdown.consistency },
            ].map((item) => (
              <div key={item.label} className="rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/70 p-3">
                <p className="text-[11px] text-[var(--cw-text-secondary)]">{item.label}</p>
                <p className="mt-1 font-mono-num text-lg font-bold text-[var(--cw-text)]">{item.val}/100</p>
                <div className="mt-2 h-1.5 rounded-full bg-[var(--cw-card)] overflow-hidden">
                  <div
                    className="h-full rounded-full"
                    style={{
                      width: `${item.val}%`,
                      background: "linear-gradient(90deg, var(--cw-accent-2), var(--cw-accent))",
                    }}
                  />
                </div>
              </div>
            ))}
          </div>
        </Card>
      )}

      {isLoading ? (
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-40" />)}
        </div>
      ) : recs.length === 0 ? (
        <EmptyState
          icon={<Lightbulb className="h-6 w-6" />}
          title="No active recommendations"
          description="You're all caught up. Refresh after additional charging sessions to inspect updated habit patterns."
        />
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          {recs.map((r) => (
            <Card key={r.id} className="flex flex-col justify-between gap-4">
              <div className="space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge tone={r.priority === "high" ? "danger" : r.priority === "medium" ? "warning" : "neutral"}>
                      {r.priority.toUpperCase()} PRIORITY
                    </Badge>
                    <Badge tone="neutral">{r.category}</Badge>
                  </div>
                  <Button size="sm" variant="ghost" onClick={() => dismissMutation.mutate(r.id)}>
                    <Check className="h-3.5 w-3.5" /> Dismiss
                  </Button>
                </div>
                <CardHeader title={r.title} subtitle={r.device_name || "Account-wide insight"} className="mb-1" />
                <p className="text-sm leading-relaxed text-[var(--cw-text-secondary)]">{r.message}</p>
              </div>

              <div className="space-y-2 border-t border-[var(--cw-border)] pt-3">
                {r.suggested_action && (
                  <p className="text-xs font-medium text-[var(--cw-accent)]">
                    Suggested action: {r.suggested_action}
                  </p>
                )}
                {r.evidence && (
                  <div className="flex flex-wrap gap-1.5">
                    {Object.entries(r.evidence).map(([k, v]) => (
                      <span
                        key={k}
                        className="rounded-full bg-[var(--cw-bg-secondary)] px-2.5 py-0.5 font-mono text-[10px] text-[var(--cw-text-secondary)]"
                      >
                        {k.replace(/_/g, " ")}: {String(v)}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
