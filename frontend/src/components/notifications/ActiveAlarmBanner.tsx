import { AnimatePresence, motion } from "framer-motion";
import { AlarmClock, BellRing, Check, Clock, Volume2, VolumeX, X } from "lucide-react";
import { useLive } from "../../contexts/LiveContext";
import { Button } from "../ui/Button";

export function ActiveAlarmOverlay() {
  const {
    activeAlarm,
    alarmBlockedByBrowser,
    desktopAlarmActive,
    dismissActiveAlarm,
    snoozeActiveAlarm,
    replayAlarmAudio,
    stopAlarmAudio,
    toasts,
    removeToast,
  } = useLive();

  return (
    <>
      {/* Active Alarm Modal Banner */}
      <AnimatePresence>
        {activeAlarm && (
          <motion.div
            initial={{ opacity: 0, y: -28, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -24, scale: 0.96 }}
            transition={{ type: "spring", stiffness: 320, damping: 26 }}
            className="fixed top-5 left-1/2 z-[60] w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 rounded-2xl border border-[var(--cw-accent)]/50 cw-glass p-5 shadow-2xl"
          >
            <div className="flex items-start gap-3.5">
              <div className="flex h-11 w-11 shrink-0 items-center justify-center rounded-xl bg-[var(--cw-accent-soft)] text-[var(--cw-accent)]">
                <BellRing className="h-5 w-5 animate-bounce" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[10px] font-semibold uppercase tracking-widest text-[var(--cw-accent)]">
                    ChargeWise Alarm
                  </span>
                </div>
                <h4 className="mt-0.5 font-display text-base font-semibold text-[var(--cw-text)]">
                  {activeAlarm.title}
                </h4>
                <p className="mt-1 text-xs text-[var(--cw-text-secondary)]">{activeAlarm.message}</p>
                {desktopAlarmActive && (
                  <p className="mt-2 rounded-lg bg-[var(--cw-accent-soft)] px-2.5 py-1.5 text-[11px] text-[var(--cw-accent)]">
                    Playing natively through your computer&apos;s speakers (bypasses browser tab throttling).
                  </p>
                )}
                {alarmBlockedByBrowser && !desktopAlarmActive && (
                  <p className="mt-2 rounded-lg bg-[var(--cw-warning-soft)] px-2.5 py-1.5 text-[11px] text-[var(--cw-warning)]">
                    Audio autoplay was blocked by your browser policy. Click Play Sound or enable Native Desktop Alarm in Settings.
                  </p>
                )}
                <div className="mt-3.5 flex flex-wrap items-center gap-2">
                  <Button size="sm" onClick={dismissActiveAlarm}>
                    <Check className="h-3.5 w-3.5" /> Dismiss
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => snoozeActiveAlarm(5)}>
                    <Clock className="h-3.5 w-3.5" /> Snooze 5m
                  </Button>
                  <Button size="sm" variant="secondary" onClick={() => snoozeActiveAlarm(10)}>
                    <AlarmClock className="h-3.5 w-3.5" /> 10m
                  </Button>
                  <Button size="sm" variant="ghost" onClick={replayAlarmAudio}>
                    <Volume2 className="h-3.5 w-3.5" /> Play Sound
                  </Button>
                  <Button size="sm" variant="ghost" onClick={stopAlarmAudio}>
                    <VolumeX className="h-3.5 w-3.5" /> Stop Sound
                  </Button>
                </div>
              </div>
            </div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Subtle Toast Stack */}
      <div className="pointer-events-none fixed bottom-5 right-5 z-[55] flex w-[calc(100%-2.5rem)] max-w-sm flex-col gap-2.5">
        <AnimatePresence>
          {toasts.map((t) => {
            const borderTone =
              t.tone === "success"
                ? "border-[var(--cw-accent)]/40"
                : t.tone === "warning"
                  ? "border-[var(--cw-warning)]/40"
                  : t.tone === "danger"
                    ? "border-[var(--cw-danger)]/40"
                    : "border-[var(--cw-border-strong)]";
            return (
              <motion.div
                key={t.id}
                initial={{ opacity: 0, x: 24, scale: 0.96 }}
                animate={{ opacity: 1, x: 0, scale: 1 }}
                exit={{ opacity: 0, x: 24, scale: 0.96 }}
                className={`pointer-events-auto rounded-xl border ${borderTone} cw-glass p-3.5 shadow-xl`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <p className="text-xs font-semibold text-[var(--cw-text)]">{t.title}</p>
                    <p className="mt-0.5 text-xs text-[var(--cw-text-secondary)]">{t.message}</p>
                  </div>
                  <button
                    onClick={() => removeToast(t.id)}
                    className="rounded p-0.5 text-[var(--cw-text-secondary)] hover:text-[var(--cw-text)] cursor-pointer"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </div>
              </motion.div>
            );
          })}
        </AnimatePresence>
      </div>
    </>
  );
}
