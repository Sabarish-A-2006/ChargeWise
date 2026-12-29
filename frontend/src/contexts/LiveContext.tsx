import { createContext, useCallback, useContext, useEffect, useRef, useState, type ReactNode } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { apiFetch, getWsUrl } from "../lib/api";
import { isBrowserAudioUnlocked, playAlarmSound, stopAlarmSound, unlockBrowserAudio } from "../lib/audio";
import { showBrowserNotification } from "../lib/notifications";
import type { AlarmSoundType, NotificationItem } from "../lib/types";
import { useAuth } from "./AuthContext";

interface ToastMessage {
  id: string;
  title: string;
  message: string;
  tone: "info" | "success" | "warning" | "danger";
}

interface LiveContextValue {
  wsStatus: "connected" | "connecting" | "offline";
  lastUpdateAt: string | null;
  activeAlarm: NotificationItem | null;
  alarmBlockedByBrowser: boolean;
  desktopAlarmActive: boolean;
  browserAudioUnlocked: boolean;
  unlockAudio: () => Promise<boolean>;
  dismissActiveAlarm: () => Promise<void>;
  snoozeActiveAlarm: (minutes: number) => Promise<void>;
  replayAlarmAudio: () => void;
  stopAlarmAudio: () => void;
  pushToast: (title: string, message: string, tone?: ToastMessage["tone"]) => void;
  toasts: ToastMessage[];
  removeToast: (id: string) => void;
  triggerAlarmBanner: (notification: NotificationItem, playSound?: boolean, isDesktopActive?: boolean) => void;
}

const LiveContext = createContext<LiveContextValue | undefined>(undefined);

export function LiveProvider({ children }: { children: ReactNode }) {
  const { token, user } = useAuth();
  const queryClient = useQueryClient();
  const [wsStatus, setWsStatus] = useState<"connected" | "connecting" | "offline">("offline");
  const [lastUpdateAt, setLastUpdateAt] = useState<string | null>(null);
  const [activeAlarm, setActiveAlarm] = useState<NotificationItem | null>(null);
  const [alarmBlockedByBrowser, setAlarmBlockedByBrowser] = useState(false);
  const [desktopAlarmActive, setDesktopAlarmActive] = useState(false);
  const [browserAudioUnlocked, setBrowserAudioUnlocked] = useState<boolean>(() => isBrowserAudioUnlocked());
  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const wsRef = useRef<WebSocket | null>(null);
  const reconnectRef = useRef<number | null>(null);
  const pingRef = useRef<number | null>(null);

  const removeToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback((title: string, message: string, tone: ToastMessage["tone"] = "info") => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, title, message, tone }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 5200);
  }, []);

  const unlockAudio = useCallback(async () => {
    const ok = await unlockBrowserAudio();
    setBrowserAudioUnlocked(ok);
    return ok;
  }, []);

  // Automatically unlock browser audio on first real user interaction with the tab
  useEffect(() => {
    if (browserAudioUnlocked) return;
    const onGesture = () => {
      void unlockBrowserAudio().then((ok) => {
        if (ok) setBrowserAudioUnlocked(true);
      });
    };
    window.addEventListener("pointerdown", onGesture, { once: true });
    window.addEventListener("keydown", onGesture, { once: true });
    return () => {
      window.removeEventListener("pointerdown", onGesture);
      window.removeEventListener("keydown", onGesture);
    };
  }, [browserAudioUnlocked]);

  const stopAlarmAudio = useCallback(() => {
    stopAlarmSound();
    setDesktopAlarmActive(false);
    void apiFetch("/api/notifications/stop-desktop-alarm", { method: "POST" }).catch(() => undefined);
  }, []);

  const triggerAlarmBanner = useCallback(
    (notification: NotificationItem, playSound = true, isDesktopActive = false) => {
      setActiveAlarm(notification);
      setDesktopAlarmActive(isDesktopActive);
      if (isDesktopActive) {
        setAlarmBlockedByBrowser(false);
        return;
      }
      if (playSound && (user?.preferences?.alarm_enabled ?? true)) {
        const sound = (notification.alarm_sound || user?.preferences?.alarm_sound || "pulse_chime") as AlarmSoundType;
        const volume = user?.preferences?.alarm_volume ?? 0.75;
        const cacheKey = user?.preferences?.custom_alarm_filename
          ? `${user.preferences.custom_alarm_filename}-${user.preferences.custom_alarm_size_bytes || 0}`
          : undefined;
        void playAlarmSound(sound, volume, { loop: sound === "custom", cacheKey }).then((played) => {
          setAlarmBlockedByBrowser(!played);
          if (played) setBrowserAudioUnlocked(true);
        });
      } else {
        setAlarmBlockedByBrowser(false);
      }
    },
    [
      user?.preferences?.alarm_enabled,
      user?.preferences?.alarm_sound,
      user?.preferences?.alarm_volume,
      user?.preferences?.custom_alarm_filename,
      user?.preferences?.custom_alarm_size_bytes,
    ]
  );

  const replayAlarmAudio = useCallback(() => {
    if (!activeAlarm) return;
    const sound = (activeAlarm.alarm_sound || user?.preferences?.alarm_sound || "pulse_chime") as AlarmSoundType;
    const cacheKey = user?.preferences?.custom_alarm_filename
      ? `${user.preferences.custom_alarm_filename}-${user.preferences.custom_alarm_size_bytes || 0}`
      : undefined;
    void playAlarmSound(sound, user?.preferences?.alarm_volume ?? 0.75, { loop: sound === "custom", cacheKey }).then(
      (played) => {
        setAlarmBlockedByBrowser(!played);
        if (played) setBrowserAudioUnlocked(true);
      }
    );
  }, [
    activeAlarm,
    user?.preferences?.alarm_sound,
    user?.preferences?.alarm_volume,
    user?.preferences?.custom_alarm_filename,
    user?.preferences?.custom_alarm_size_bytes,
  ]);

  const dismissActiveAlarm = useCallback(async () => {
    stopAlarmSound();
    setDesktopAlarmActive(false);
    if (!activeAlarm) return;
    const id = activeAlarm.id;
    setActiveAlarm(null);
    setAlarmBlockedByBrowser(false);
    try {
      await apiFetch(`/api/notifications/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ action: "dismiss" }),
      });
      queryClient.invalidateQueries({ queryKey: ["notifications"] });
    } catch {
      // ignore
    }
  }, [activeAlarm, queryClient]);

  const snoozeActiveAlarm = useCallback(
    async (minutes: number) => {
      stopAlarmSound();
      setDesktopAlarmActive(false);
      if (!activeAlarm) return;
      const id = activeAlarm.id;
      setActiveAlarm(null);
      setAlarmBlockedByBrowser(false);
      try {
        await apiFetch(`/api/notifications/${id}`, {
          method: "PATCH",
          body: JSON.stringify({ action: "snooze", snooze_minutes: minutes }),
        });
        pushToast("Alarm snoozed", `We'll alert you again in ${minutes} minute(s).`, "info");
        queryClient.invalidateQueries({ queryKey: ["notifications"] });
      } catch {
        pushToast("Could not snooze alarm", "Please retry from the Notification Center.", "danger");
      }
    },
    [activeAlarm, pushToast, queryClient]
  );

  useEffect(() => {
    if (!token || !user) {
      setWsStatus("offline");
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
      return;
    }

    let cancelled = false;
    let attempt = 0;

    const connect = () => {
      if (cancelled) return;
      setWsStatus("connecting");
      const socket = new WebSocket(getWsUrl(token));
      wsRef.current = socket;

      socket.onopen = () => {
        if (cancelled) return;
        attempt = 0;
        setWsStatus("connected");
        if (pingRef.current) window.clearInterval(pingRef.current);
        pingRef.current = window.setInterval(() => {
          if (socket.readyState === WebSocket.OPEN) {
            socket.send("ping");
          }
        }, 25000);
      };

      socket.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.type === "battery_update") {
            setLastUpdateAt(new Date().toISOString());
            queryClient.invalidateQueries({ queryKey: ["devices"] });
            queryClient.invalidateQueries({ queryKey: ["device-history", msg.device_id] });
            queryClient.invalidateQueries({ queryKey: ["prediction-latest", msg.device_id] });
            queryClient.invalidateQueries({ queryKey: ["analytics-overview"] });
          } else if (msg.type === "notification" && msg.notification) {
            const notif = msg.notification as NotificationItem;
            queryClient.invalidateQueries({ queryKey: ["notifications"] });
            if (user?.preferences?.browser_push_enabled) {
              showBrowserNotification(notif.title, notif.message, notif.id);
            }
            if ((msg.play_alarm || msg.desktop_alarm_active) && notif.is_alarm) {
              triggerAlarmBanner(notif, Boolean(msg.play_alarm), Boolean(msg.desktop_alarm_active));
            } else {
              pushToast(notif.title, notif.message, notif.severity || "info");
            }
          }
        } catch {
          // ignore malformed messages
        }
      };

      socket.onclose = () => {
        if (pingRef.current) {
          window.clearInterval(pingRef.current);
          pingRef.current = null;
        }
        if (cancelled) return;
        setWsStatus("offline");
        attempt += 1;
        const waitMs = Math.min(20000, 1500 * Math.pow(1.6, attempt));
        reconnectRef.current = window.setTimeout(connect, waitMs);
      };

      socket.onerror = () => {
        socket.close();
      };
    };

    connect();

    return () => {
      cancelled = true;
      if (reconnectRef.current) window.clearTimeout(reconnectRef.current);
      if (pingRef.current) window.clearInterval(pingRef.current);
      if (wsRef.current) {
        wsRef.current.close();
        wsRef.current = null;
      }
    };
  }, [token, user, queryClient, pushToast, triggerAlarmBanner]);

  return (
    <LiveContext.Provider
      value={{
        wsStatus,
        lastUpdateAt,
        activeAlarm,
        alarmBlockedByBrowser,
        desktopAlarmActive,
        browserAudioUnlocked,
        unlockAudio,
        dismissActiveAlarm,
        snoozeActiveAlarm,
        replayAlarmAudio,
        stopAlarmAudio,
        pushToast,
        toasts,
        removeToast,
        triggerAlarmBanner,
      }}
    >
      {children}
    </LiveContext.Provider>
  );
}

export function useLive() {
  const ctx = useContext(LiveContext);
  if (!ctx) throw new Error("useLive must be used inside LiveProvider");
  return ctx;
}
