import { useEffect, useRef, useState, type DragEvent, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlarmClock,
  AlertTriangle,
  Bell,
  BellRing,
  Check,
  CheckCheck,
  CheckCircle2,
  Clock,
  Laptop,
  Mail,
  Music2,
  Plus,
  Send,
  Square,
  Trash2,
  Upload,
  Volume2,
} from "lucide-react";
import { useAuth } from "../contexts/AuthContext";
import { useLive } from "../contexts/LiveContext";
import { apiFetch } from "../lib/api";
import {
  ALARM_SOUND_OPTIONS,
  CUSTOM_RINGTONE_ACCEPT,
  MAX_RINGTONE_BYTES,
  formatFileSize,
  invalidateCustomRingtoneCache,
  playAlarmSound,
  stopAlarmSound,
} from "../lib/audio";
import { formatDateTime, formatNotificationType } from "../lib/format";
import {
  browserNotificationStatus,
  requestBrowserNotificationPermission,
  subscribeToWebPush,
} from "../lib/notifications";
import type {
  AlarmSoundType,
  Device,
  NotificationItem,
  PushConfig,
  ScheduledReminder,
  UserPreference,
} from "../lib/types";
import { Badge } from "../components/ui/Badge";
import { Button } from "../components/ui/Button";
import { Card, CardHeader } from "../components/ui/Card";
import { Input, Select } from "../components/ui/Input";
import { EmptyState, Toggle } from "../components/ui/Feedback";

const PERCENT_PRESETS = [80, 85, 90, 95, 100];

export function NotificationsPage() {
  const { user, updatePreferences, applyPreferences } = useAuth();
  const { pushToast, triggerAlarmBanner, browserAudioUnlocked, unlockAudio } = useLive();
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<"inbox" | "alarms" | "reminders">("inbox");
  const [statusFilter, setStatusFilter] = useState<string>("all");
  const [browserPerm, setBrowserPerm] = useState<string>(() => browserNotificationStatus());
  const [uploadingRingtone, setUploadingRingtone] = useState(false);
  const [removingRingtone, setRemovingRingtone] = useState(false);
  const [draggingFile, setDraggingFile] = useState(false);
  const [previewingCustom, setPreviewingCustom] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    return () => {
      stopAlarmSound();
    };
  }, []);

  // Percentage alarm form
  const [remLabel, setRemLabel] = useState("");
  const [remTarget, setRemTarget] = useState(80);
  const [remDeviceId, setRemDeviceId] = useState("");

  const prefs = user?.preferences;

  const { data: notifications = [] } = useQuery({
    queryKey: ["notifications", statusFilter],
    queryFn: () =>
      apiFetch<NotificationItem[]>(
        `/api/notifications${statusFilter !== "all" ? `?status=${statusFilter}` : ""}`
      ),
  });

  const { data: reminders = [] } = useQuery({
    queryKey: ["reminders"],
    queryFn: () => apiFetch<ScheduledReminder[]>("/api/notifications/reminders"),
  });

  const { data: devices = [] } = useQuery({
    queryKey: ["devices"],
    queryFn: () => apiFetch<Device[]>("/api/devices"),
  });

  const { data: pushConfig } = useQuery({
    queryKey: ["push-config"],
    queryFn: () => apiFetch<PushConfig>("/api/notifications/push-config"),
  });

  const patchNotifMutation = useMutation({
    mutationFn: ({ id, action, snooze_minutes }: { id: string; action: string; snooze_minutes?: number }) =>
      apiFetch<NotificationItem>(`/api/notifications/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ action, snooze_minutes }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const deleteNotifMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/notifications/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["notifications"] }),
  });

  const readAllMutation = useMutation({
    mutationFn: () => apiFetch("/api/notifications/read-all", { method: "POST" }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      pushToast("Inbox cleared", "All notifications marked as read.", "success");
    },
  });

  const testAlarmMutation = useMutation({
    mutationFn: () =>
      apiFetch<NotificationItem>("/api/notifications/test-alarm", {
        method: "POST",
        body: JSON.stringify({
          title: "Test Charging Alarm",
          message: "Dispatched by the ChargeWise AI backend notification engine.",
        }),
      }),
    onSuccess: (notif) => {
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
      const desktopAudio = notif.delivery_channels?.desktop_audio as { played?: boolean } | undefined;
      const desktopPlayed = Boolean(desktopAudio?.played);
      triggerAlarmBanner(notif, !desktopPlayed, desktopPlayed);
    },
  });

  const createReminderMutation = useMutation({
    mutationFn: () =>
      apiFetch<ScheduledReminder>("/api/notifications/reminders", {
        method: "POST",
        body: JSON.stringify({
          label: remLabel.trim() || `Unplug at ${remTarget}%`,
          target_percentage: remTarget,
          device_id: remDeviceId || null,
        }),
      }),
    onSuccess: (created) => {
      setRemLabel("");
      queryClient.invalidateQueries({ queryKey: ["reminders"] });
      pushToast(
        "Percentage alarm added",
        `Will notify and ring when charging reaches ${created.target_percentage}%.`,
        "success"
      );
    },
  });

  const toggleReminderMutation = useMutation({
    mutationFn: ({ id, is_active }: { id: string; is_active: boolean }) =>
      apiFetch(`/api/notifications/reminders/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ is_active }),
      }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reminders"] }),
  });

  const deleteReminderMutation = useMutation({
    mutationFn: (id: string) => apiFetch(`/api/notifications/reminders/${id}`, { method: "DELETE" }),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["reminders"] }),
  });

  const handleEnableBrowserPush = async () => {
    const perm = await requestBrowserNotificationPermission();
    setBrowserPerm(perm);
    if (perm === "granted") {
      if (pushConfig?.web_push_configured && pushConfig.vapid_public_key) {
        try {
          await subscribeToWebPush(pushConfig.vapid_public_key);
        } catch {
          // graceful fallback to Notification API only
        }
      }
      await updatePreferences({ browser_push_enabled: true });
      pushToast("Browser notifications enabled", "You will receive desktop notifications when permitted.", "success");
    } else {
      pushToast("Permission not granted", `Browser notification status: ${perm}`, "warning");
    }
  };

  const handlePref = async (patch: Record<string, unknown>) => {
    try {
      await updatePreferences(patch);
      pushToast("Preference saved", "Notification setting updated.", "success");
    } catch (err) {
      pushToast("Failed to save", err instanceof Error ? err.message : "Error", "danger");
    }
  };

  const handleRingtoneUpload = async (file: File | undefined) => {
    if (!file) return;
    if (file.size > MAX_RINGTONE_BYTES) {
      pushToast("File too large", "Please choose an audio file under 10 MB.", "warning");
      return;
    }
    setUploadingRingtone(true);
    stopAlarmSound();
    setPreviewingCustom(false);
    try {
      const formData = new FormData();
      formData.append("file", file);
      const updated = await apiFetch<UserPreference>("/api/notifications/ringtone", {
        method: "POST",
        body: formData,
      });
      invalidateCustomRingtoneCache();
      applyPreferences(updated);
      pushToast(
        "Custom ringtone saved",
        `${updated.custom_alarm_filename || file.name} is now your active alarm sound.`,
        "success"
      );
    } catch (err) {
      pushToast("Upload failed", err instanceof Error ? err.message : "Could not upload ringtone.", "danger");
    } finally {
      setUploadingRingtone(false);
      if (fileInputRef.current) fileInputRef.current.value = "";
    }
  };

  const handleRingtoneRemove = async () => {
    setRemovingRingtone(true);
    stopAlarmSound();
    setPreviewingCustom(false);
    try {
      const updated = await apiFetch<UserPreference>("/api/notifications/ringtone", {
        method: "DELETE",
      });
      invalidateCustomRingtoneCache();
      applyPreferences(updated);
      pushToast("Custom ringtone removed", "Switched back to built-in Pulse Chime.", "info");
    } catch (err) {
      pushToast("Remove failed", err instanceof Error ? err.message : "Error", "danger");
    } finally {
      setRemovingRingtone(false);
    }
  };

  const handleToggleCustomPreview = async () => {
    if (previewingCustom) {
      stopAlarmSound();
      setPreviewingCustom(false);
      return;
    }
    const cacheKey = prefs?.custom_alarm_filename
      ? `${prefs.custom_alarm_filename}-${prefs.custom_alarm_size_bytes || 0}`
      : undefined;
    setPreviewingCustom(true);
    const played = await playAlarmSound("custom", prefs?.alarm_volume ?? 0.75, {
      loop: false,
      cacheKey,
      onEnded: () => setPreviewingCustom(false),
    });
    if (!played) {
      setPreviewingCustom(false);
      pushToast("Playback blocked", "Browser blocked audio playback. Click Preview again or check tab mute.", "warning");
    }
  };

  const handleDropRingtone = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    setDraggingFile(false);
    const dropped = e.dataTransfer.files?.[0];
    void handleRingtoneUpload(dropped);
  };

  const submitReminder = (e: FormEvent) => {
    e.preventDefault();
    createReminderMutation.mutate();
  };

  return (
    <div className="space-y-4 sm:space-y-6">
      <div className="flex flex-col items-stretch gap-3 sm:flex-row sm:items-end sm:justify-between sm:gap-4">
        <div>
          <h1 className="font-display text-2xl font-bold text-[var(--cw-text)]">Notification &amp; Alarm Center</h1>
          <p className="mt-1 text-sm text-[var(--cw-text-secondary)]">
            Percentage-based charging alarms, custom ringtones, native speaker alerts, and snooze/dismiss controls.
          </p>
        </div>
        <Button className="w-full sm:w-auto" onClick={() => testAlarmMutation.mutate()} loading={testAlarmMutation.isPending}>
          <BellRing className="h-4 w-4" /> Test Backend Alarm
        </Button>
      </div>

      {/* Tabs */}
      <div className="max-w-full overflow-x-auto rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)] p-1">
        <div className="inline-flex min-w-full w-max">
        {(
          [
            { id: "inbox", label: "Inbox & History" },
            { id: "alarms", label: "Alarm & Channel Setup" },
            { id: "reminders", label: "Percentage Alarms" },
          ] as const
        ).map((item) => (
          <button
            key={item.id}
            onClick={() => setTab(item.id)}
            className={`min-h-10 whitespace-nowrap rounded-lg px-3 py-1.5 text-xs font-semibold transition cursor-pointer sm:px-4 ${
              tab === item.id
                ? "bg-[var(--cw-card)] text-[var(--cw-accent)] shadow-sm"
                : "text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)]"
            }`}
          >
            {item.label}
          </button>
        ))}
        </div>
      </div>

      {tab === "inbox" && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-2">
              {["all", "unread", "snoozed", "read", "dismissed"].map((s) => (
                <button
                  key={s}
                  onClick={() => setStatusFilter(s)}
                  className={`rounded-full border px-3 py-1 text-xs capitalize transition cursor-pointer ${
                    statusFilter === s
                      ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]"
                      : "border-[var(--cw-border)] bg-[var(--cw-card)] text-[var(--cw-text-secondary)]"
                  }`}
                >
                  {s}
                </button>
              ))}
            </div>
            <Button size="sm" variant="ghost" onClick={() => readAllMutation.mutate()}>
              <CheckCheck className="h-3.5 w-3.5" /> Mark all read
            </Button>
          </div>

          {notifications.length === 0 ? (
            <EmptyState
              icon={<Bell className="h-6 w-6" />}
              title="No notifications matching filter"
              description="Alarms and alerts dispatched by the backend scheduler will appear here with snooze and dismissal controls."
            />
          ) : (
            <div className="space-y-3">
              {notifications.map((n) => (
                <Card key={n.id} className={n.status === "unread" ? "border-[var(--cw-accent)]/35" : ""}>
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="min-w-0 flex-1 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge
                          tone={
                            n.severity === "warning"
                              ? "warning"
                              : n.severity === "danger"
                                ? "danger"
                                : n.severity === "success"
                                  ? "accent"
                                  : "teal"
                          }
                        >
                          {formatNotificationType(n.notification_type)}
                        </Badge>
                        {n.is_alarm && <Badge tone="accent">ALARM</Badge>}
                        <span className="text-[11px] uppercase tracking-wider text-[var(--cw-text-secondary)]">
                          {n.status}
                        </span>
                      </div>
                      <h4 className="font-display text-sm font-semibold text-[var(--cw-text)]">{n.title}</h4>
                      <p className="text-xs text-[var(--cw-text-secondary)]">{n.message}</p>
                      <p className="text-[10px] text-[var(--cw-text-secondary)]/80">
                        {formatDateTime(n.created_at)}
                        {n.device_name ? ` · ${n.device_name}` : ""}
                        {n.snoozed_until ? ` · Snoozed until ${formatDateTime(n.snoozed_until)}` : ""}
                      </p>
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5">
                      {n.status === "unread" && (
                        <Button size="sm" variant="secondary" onClick={() => patchNotifMutation.mutate({ id: n.id, action: "read" })}>
                          <Check className="h-3.5 w-3.5" /> Read
                        </Button>
                      )}
                      {n.status !== "dismissed" && (
                        <>
                          <Button size="sm" variant="ghost" onClick={() => patchNotifMutation.mutate({ id: n.id, action: "snooze", snooze_minutes: 10 })}>
                            <Clock className="h-3.5 w-3.5" /> Snooze 10m
                          </Button>
                          <Button size="sm" variant="ghost" onClick={() => patchNotifMutation.mutate({ id: n.id, action: "dismiss" })}>
                            Dismiss
                          </Button>
                        </>
                      )}
                      <Button size="icon" variant="ghost" onClick={() => deleteNotifMutation.mutate(n.id)}>
                        <Trash2 className="h-3.5 w-3.5" />
                      </Button>
                    </div>
                  </div>
                </Card>
              ))}
            </div>
          )}
        </div>
      )}

      {tab === "alarms" && prefs && (
        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader
              title="Sound Alarm Studio"
              subtitle="Plays natively through your computer speakers or in-tab via Web Audio"
            />
            <div className="space-y-4">
              {/* Smart Native Desktop + Browser Audio Status (Replaces static warning) */}
              <div className="space-y-2.5 rounded-xl border border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/70 p-3.5">
                {pushConfig?.desktop_alarm_available && prefs.desktop_alarm_enabled ? (
                  <div className="flex items-start gap-2.5 text-xs">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent)]" />
                    <div className="min-w-0 flex-1">
                      <p className="font-semibold text-[var(--cw-text)]">
                        Native {pushConfig.desktop_alarm_platform} Alarm Active
                      </p>
                      <p className="mt-0.5 text-[11px] leading-relaxed text-[var(--cw-text-secondary)]">
                        Alarms play directly through your speakers via <code className="font-mono">{pushConfig.desktop_alarm_player}</code>
                        {pushConfig.desktop_notifier_available ? " with native OS banner alerts" : ""} — even when this browser tab is closed, locked, or in the background.
                        {pushConfig.desktop_alarm_formats.length > 0 && ` Native formats: ${pushConfig.desktop_alarm_formats.join(", ")}.`}
                      </p>
                    </div>
                  </div>
                ) : (
                  <div className="flex flex-wrap items-start justify-between gap-2.5 text-xs">
                    <div className="flex items-start gap-2.5 min-w-0 flex-1">
                      {browserAudioUnlocked ? (
                        <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-accent)]" />
                      ) : (
                        <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[var(--cw-warning)]" />
                      )}
                      <div>
                        <p className="font-semibold text-[var(--cw-text)]">
                          {browserAudioUnlocked ? "Browser Audio Unlocked for This Tab" : "Browser Audio Locked"}
                        </p>
                        <p className="mt-0.5 text-[11px] text-[var(--cw-text-secondary)]">
                          {pushConfig?.desktop_alarm_available
                            ? "Enable Native Desktop Alarm below so alarms ring even if this tab is closed or throttled."
                            : browserAudioUnlocked
                              ? "In-tab alarms are ready. Keep this tab open, or configure email/Telegram for closed-tab delivery."
                              : "Click Unlock Audio so your browser permits alarm playback in this tab."}
                        </p>
                      </div>
                    </div>
                    {!browserAudioUnlocked && (
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() => {
                          void unlockAudio().then((ok) => {
                            pushToast(
                              ok ? "Browser audio unlocked" : "Could not unlock audio",
                              ok
                                ? "In-tab alarms are ready to play."
                                : "Check that your browser allows sound on this site.",
                              ok ? "success" : "warning"
                            );
                          });
                        }}
                      >
                        Unlock Audio
                      </Button>
                    )}
                  </div>
                )}

                {pushConfig?.desktop_alarm_available && (
                  <div className="border-t border-[var(--cw-border)] pt-2.5">
                    <Toggle
                      label={`Native ${pushConfig.desktop_alarm_platform} Speaker Alarm`}
                      description="Bypass browser tab throttling by ringing directly through the OS"
                      checked={prefs.desktop_alarm_enabled}
                      onChange={(v) => handlePref({ desktop_alarm_enabled: v })}
                    />
                  </div>
                )}
              </div>

              {!pushConfig?.desktop_alarm_available && (
                <div className="flex items-center gap-2 rounded-xl bg-[var(--cw-bg-secondary)]/50 px-3 py-2 text-[11px] text-[var(--cw-text-secondary)]">
                  <Laptop className="h-3.5 w-3.5 shrink-0" />
                  <span>{pushConfig?.desktop_alarm_reason || "Native desktop playback unavailable on this server."}</span>
                </div>
              )}

              <Toggle
                label="Enable Audible Alarms"
                description="Play selected ringtone when completion alarms arrive"
                checked={prefs.alarm_enabled}
                onChange={(v) => handlePref({ alarm_enabled: v })}
              />

              {/* Custom Ringtone Upload / Selection */}
              <div className="space-y-2">
                <p className="text-xs font-medium text-[var(--cw-text-secondary)]">Your Custom Ringtone</p>
                <input
                  ref={fileInputRef}
                  type="file"
                  accept={CUSTOM_RINGTONE_ACCEPT}
                  className="hidden"
                  onChange={(e) => void handleRingtoneUpload(e.target.files?.[0])}
                />

                {prefs.custom_alarm_filename ? (
                  <div
                    onClick={() => handlePref({ alarm_sound: "custom" })}
                    className={`cursor-pointer rounded-xl border p-3.5 transition ${
                      prefs.alarm_sound === "custom"
                        ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)]"
                        : "border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/70 hover:border-[var(--cw-accent)]/50"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div className="flex items-start gap-2.5 min-w-0">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-[var(--cw-card)] border border-[var(--cw-border-strong)] text-[var(--cw-accent)]">
                          <Music2 className="h-4 w-4" />
                        </div>
                        <div className="min-w-0">
                          <div className="flex flex-wrap items-center gap-1.5">
                            <p className="truncate text-sm font-semibold text-[var(--cw-text)]">
                              {prefs.custom_alarm_filename}
                            </p>
                            {prefs.alarm_sound === "custom" && <Badge tone="accent">Active</Badge>}
                          </div>
                          <p className="text-[11px] text-[var(--cw-text-secondary)]">
                            {formatFileSize(prefs.custom_alarm_size_bytes)} · Loops until dismissed or snoozed
                          </p>
                        </div>
                      </div>
                      <div className="flex flex-wrap items-center gap-1.5" onClick={(e) => e.stopPropagation()}>
                        <Button size="sm" variant="secondary" onClick={() => void handleToggleCustomPreview()}>
                          {previewingCustom ? (
                            <>
                              <Square className="h-3 w-3 fill-current" /> Stop
                            </>
                          ) : (
                            <>
                              <Volume2 className="h-3.5 w-3.5" /> Preview
                            </>
                          )}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          loading={uploadingRingtone}
                          onClick={() => fileInputRef.current?.click()}
                        >
                          <Upload className="h-3.5 w-3.5" /> Replace
                        </Button>
                        <Button
                          size="icon"
                          variant="ghost"
                          title="Remove custom ringtone"
                          loading={removingRingtone}
                          onClick={() => void handleRingtoneRemove()}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <div
                    onDragOver={(e) => {
                      e.preventDefault();
                      setDraggingFile(true);
                    }}
                    onDragLeave={() => setDraggingFile(false)}
                    onDrop={handleDropRingtone}
                    onClick={() => fileInputRef.current?.click()}
                    className={`flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed px-4 py-6 text-center transition ${
                      draggingFile
                        ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)]"
                        : "border-[var(--cw-border-strong)] bg-[var(--cw-bg-secondary)]/45 hover:border-[var(--cw-accent)]/60"
                    }`}
                  >
                    <div className="mb-2 flex h-10 w-10 items-center justify-center rounded-xl bg-[var(--cw-card)] border border-[var(--cw-border-strong)] text-[var(--cw-accent)]">
                      <Upload className="h-4 w-4" />
                    </div>
                    <p className="text-sm font-semibold text-[var(--cw-text)]">
                      {uploadingRingtone ? "Uploading ringtone..." : "Upload your alarm ringtone"}
                    </p>
                    <p className="mt-1 text-[11px] text-[var(--cw-text-secondary)]">
                      Drag &amp; drop or click to choose MP3, WAV, OGG, M4A, AAC, FLAC, or WebM (max 10 MB)
                    </p>
                  </div>
                )}
              </div>

              <div className="space-y-2">
                <p className="text-xs font-medium text-[var(--cw-text-secondary)]">Built-in Alarm Tones</p>
                {ALARM_SOUND_OPTIONS.map((opt) => {
                  const active = prefs.alarm_sound === opt.id;
                  return (
                    <div
                      key={opt.id}
                      onClick={() => handlePref({ alarm_sound: opt.id })}
                      className={`flex cursor-pointer items-center justify-between rounded-xl border p-3 transition ${
                        active
                          ? "border-[var(--cw-accent)] bg-[var(--cw-accent-soft)]"
                          : "border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/60 hover:border-[var(--cw-border-strong)]"
                      }`}
                    >
                      <div>
                        <p className="text-sm font-semibold text-[var(--cw-text)]">{opt.label}</p>
                        <p className="text-[11px] text-[var(--cw-text-secondary)]">{opt.description}</p>
                      </div>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={(e) => {
                          e.stopPropagation();
                          setPreviewingCustom(false);
                          void playAlarmSound(opt.id as AlarmSoundType, prefs.alarm_volume);
                        }}
                      >
                        <Volume2 className="h-3.5 w-3.5" /> Preview
                      </Button>
                    </div>
                  );
                })}
              </div>

              <div className="space-y-1.5 pt-2">
                <div className="flex justify-between text-xs">
                  <span className="text-[var(--cw-text-secondary)]">Volume</span>
                  <span className="font-mono-num font-semibold text-[var(--cw-text)]">{Math.round(prefs.alarm_volume * 100)}%</span>
                </div>
                <input
                  type="range"
                  min={0.1}
                  max={1}
                  step={0.05}
                  value={prefs.alarm_volume}
                  onChange={(e) => handlePref({ alarm_volume: Number(e.target.value) })}
                  className="w-full accent-[var(--cw-accent)]"
                />
              </div>

              <div className="grid grid-cols-2 gap-3 pt-2">
                <Input
                  label="Alarm Lead Time (min)"
                  type="number"
                  min={1}
                  max={30}
                  value={prefs.alarm_lead_minutes}
                  onChange={(e) => handlePref({ alarm_lead_minutes: Number(e.target.value) })}
                />
                <Input
                  label="Reminder Interval (min)"
                  type="number"
                  min={5}
                  max={120}
                  value={prefs.reminder_interval_minutes}
                  onChange={(e) => handlePref({ reminder_interval_minutes: Number(e.target.value) })}
                />
              </div>
            </div>
          </Card>

          <div className="space-y-6">
            <Card>
              <CardHeader title="Alert Types" subtitle="Enable or mute individual notification categories" />
              <div className="space-y-3.5">
                <Toggle label="Charging Completion Alert" checked={prefs.alert_completion} onChange={(v) => handlePref({ alert_completion: v })} />
                <Toggle label="Charging Almost Complete" checked={prefs.alert_almost_complete} onChange={(v) => handlePref({ alert_almost_complete: v })} />
                <Toggle label="Battery Disconnected" checked={prefs.alert_disconnected} onChange={(v) => handlePref({ alert_disconnected: v })} />
                <Toggle label="Device Connection Lost" checked={prefs.alert_connection_lost} onChange={(v) => handlePref({ alert_connection_lost: v })} />
                <Toggle label="Unusual Charging Behaviour" checked={prefs.alert_unusual_behavior} onChange={(v) => handlePref({ alert_unusual_behavior: v })} />
                <Toggle label="Custom Percentage Alarms" checked={prefs.alert_scheduled_reminder} onChange={(v) => handlePref({ alert_scheduled_reminder: v })} />
              </div>
            </Card>

            <Card>
              <CardHeader title="Delivery Channels" subtitle="Real server integration status" />
              <div className="space-y-4">
                <div className="flex items-center justify-between rounded-xl bg-[var(--cw-bg-secondary)]/70 p-3 text-xs">
                  <div>
                    <p className="font-semibold text-[var(--cw-text)]">Browser Notifications ({browserPerm})</p>
                    <p className="text-[var(--cw-text-secondary)]">
                      {pushConfig?.web_push_configured ? "Background VAPID Web Push configured" : "Local tab Notification API (VAPID keys optional)"}
                    </p>
                  </div>
                  <Button size="sm" variant="secondary" onClick={handleEnableBrowserPush}>
                    {browserPerm === "granted" ? "Subscribed" : "Enable"}
                  </Button>
                </div>

                <div className="space-y-2 rounded-xl bg-[var(--cw-bg-secondary)]/70 p-3">
                  <Toggle
                    label="Email Notifications (SMTP)"
                    description={pushConfig?.smtp_configured ? "SMTP configured on server" : "Not configured — set SMTP_* vars in .env"}
                    checked={prefs.email_enabled}
                    onChange={(v) => handlePref({ email_enabled: v })}
                  />
                  <div className="flex items-center gap-1.5 text-[10px] text-[var(--cw-text-secondary)]">
                    <Mail className="h-3 w-3" /> Delivered to {user?.email}
                  </div>
                </div>

                <div className="space-y-2 rounded-xl bg-[var(--cw-bg-secondary)]/70 p-3">
                  <Toggle
                    label="Telegram Bot Notifications"
                    description={pushConfig?.telegram_configured ? "Bot token configured on server" : "Optional — set TELEGRAM_BOT_TOKEN in .env"}
                    checked={prefs.telegram_enabled}
                    onChange={(v) => handlePref({ telegram_enabled: v })}
                  />
                  <Input
                    placeholder="Telegram Chat ID (optional)"
                    value={prefs.telegram_chat_id || ""}
                    onChange={(e) => handlePref({ telegram_chat_id: e.target.value })}
                  />
                  <div className="flex items-center gap-1.5 text-[10px] text-[var(--cw-text-secondary)]">
                    <Send className="h-3 w-3" /> Optional external channel
                  </div>
                </div>
              </div>
            </Card>
          </div>
        </div>
      )}

      {tab === "reminders" && (
        <div className="grid gap-6 lg:grid-cols-12">
          <Card className="lg:col-span-5">
            <CardHeader
              title="Create Percentage Alarm"
              subtitle="Triggers automatically when charging reaches your chosen battery %"
            />
            <form onSubmit={submitReminder} className="space-y-4">
              <Input
                label="Label (optional)"
                placeholder={`e.g. Unplug at ${remTarget}%`}
                value={remLabel}
                onChange={(e) => setRemLabel(e.target.value)}
              />

              <div className="space-y-2.5 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/60 p-4">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-medium text-[var(--cw-text-secondary)]">Trigger when battery reaches</span>
                  <span className="font-mono-num text-2xl font-bold text-[var(--cw-accent)]">{remTarget}%</span>
                </div>
                <input
                  type="range"
                  min={10}
                  max={100}
                  step={1}
                  value={remTarget}
                  onChange={(e) => setRemTarget(Number(e.target.value))}
                  className="w-full accent-[var(--cw-accent)]"
                />
                <div className="flex flex-wrap gap-1.5 pt-1">
                  {PERCENT_PRESETS.map((pct) => (
                    <button
                      type="button"
                      key={pct}
                      onClick={() => setRemTarget(pct)}
                      className={`rounded-lg px-2.5 py-1 font-mono-num text-xs font-semibold transition cursor-pointer ${
                        remTarget === pct
                          ? "bg-[var(--cw-accent)] text-[var(--cw-accent-contrast)]"
                          : "bg-[var(--cw-card)] text-[var(--cw-text-secondary)] border border-[var(--cw-border-strong)] hover:text-[var(--cw-text)]"
                      }`}
                    >
                      {pct}%
                    </button>
                  ))}
                </div>
              </div>

              <Select label="Device" value={remDeviceId} onChange={(e) => setRemDeviceId(e.target.value)}>
                <option value="">All Devices</option>
                {devices.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </Select>

              <p className="text-[11px] leading-relaxed text-[var(--cw-text-secondary)]">
                No timer needed. Whenever a connected device is plugged in and hits <strong className="text-[var(--cw-text)]">{remTarget}%</strong>, ChargeWise sends a notification and plays your selected alarm ringtone once per charging session (re-arms automatically after you unplug).
              </p>

              <Button type="submit" className="w-full" loading={createReminderMutation.isPending}>
                <Plus className="h-4 w-4" /> Add {remTarget}% Alarm
              </Button>
            </form>
          </Card>

          <Card className="lg:col-span-7">
            <CardHeader title="Active Percentage Alarms" subtitle={`${reminders.length} configured`} />
            {reminders.length === 0 ? (
              <EmptyState
                icon={<AlarmClock className="h-6 w-6" />}
                title="No custom percentage alarms"
                description="Add thresholds like 80%, 90%, or 100% to be notified and alarmed the moment your device reaches them while charging."
              />
            ) : (
              <div className="space-y-3">
                {reminders.map((r) => (
                  <div
                    key={r.id}
                    className="flex items-center justify-between gap-4 rounded-xl border border-[var(--cw-border)] bg-[var(--cw-bg-secondary)]/60 p-4"
                  >
                    <div className="flex items-center gap-3.5 min-w-0">
                      <div className="flex h-12 w-14 shrink-0 items-center justify-center rounded-xl bg-[var(--cw-accent-soft)] border border-[var(--cw-accent)]/25">
                        <span className="font-mono-num text-base font-bold text-[var(--cw-accent)]">
                          {r.target_percentage}%
                        </span>
                      </div>
                      <div className="min-w-0">
                        <p className="truncate text-sm font-semibold text-[var(--cw-text)]">{r.label}</p>
                        <p className="text-[11px] text-[var(--cw-text-secondary)]">
                          {r.device_name || "All devices"} · Triggers while charging
                          {r.last_triggered_at ? ` · Last fired ${formatDateTime(r.last_triggered_at)}` : ""}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <Toggle
                        checked={r.is_active}
                        onChange={(v) => toggleReminderMutation.mutate({ id: r.id, is_active: v })}
                      />
                      <Button size="icon" variant="ghost" onClick={() => deleteReminderMutation.mutate(r.id)}>
                        <Trash2 className="h-4 w-4" />
                      </Button>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
