import { API_BASE, getStoredToken } from "./api";
import type { AlarmSoundType } from "./types";

export const ALARM_SOUND_OPTIONS: Array<{
  id: Exclude<AlarmSoundType, "custom">;
  label: string;
  description: string;
}> = [
  { id: "pulse_chime", label: "Pulse Chime", description: "Crisp dual-tone futuristic harmonic chime" },
  { id: "horizon_bell", label: "Horizon Bell", description: "Warm resonant bell triad with gentle decay" },
  { id: "crisp_sonar", label: "Crisp Sonar", description: "Sharp high-clarity sonar ping sequence" },
  { id: "gentle_rise", label: "Gentle Rise", description: "Smooth ascending ambient arpeggio" },
];

export const CUSTOM_RINGTONE_ACCEPT = ".mp3,.wav,.ogg,.m4a,.aac,.webm,.flac,audio/*";
export const MAX_RINGTONE_BYTES = 10 * 1024 * 1024;

let sharedCtx: AudioContext | null = null;
let activeAudioEl: HTMLAudioElement | null = null;
let cachedRingtoneUrl: string | null = null;
let cachedRingtoneKey: string | null = null;

function getAudioContext(): AudioContext | null {
  if (typeof window === "undefined") return null;
  const Ctor = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext;
  if (!Ctor) return null;
  if (!sharedCtx) {
    sharedCtx = new Ctor();
  }
  if (sharedCtx.state === "suspended") {
    sharedCtx.resume().catch(() => undefined);
  }
  return sharedCtx;
}

function playTone(
  ctx: AudioContext,
  freq: number,
  startOffset: number,
  duration: number,
  volume: number,
  type: OscillatorType = "sine"
) {
  const osc = ctx.createOscillator();
  const gain = ctx.createGain();
  osc.type = type;
  osc.frequency.setValueAtTime(freq, ctx.currentTime + startOffset);
  gain.gain.setValueAtTime(0.0001, ctx.currentTime + startOffset);
  gain.gain.exponentialRampToValueAtTime(Math.max(0.001, volume * 0.35), ctx.currentTime + startOffset + 0.025);
  gain.gain.exponentialRampToValueAtTime(0.0001, ctx.currentTime + startOffset + duration);
  osc.connect(gain);
  gain.connect(ctx.destination);
  osc.start(ctx.currentTime + startOffset);
  osc.stop(ctx.currentTime + startOffset + duration + 0.04);
}

export function isBrowserAudioUnlocked(): boolean {
  if (typeof window === "undefined") return false;
  return Boolean(sharedCtx && sharedCtx.state === "running");
}

/**
 * Unlock browser audio on an explicit user gesture (pointer/click/key) so in-tab
 * alarms can play cleanly without hitting autoplay restrictions.
 */
export async function unlockBrowserAudio(): Promise<boolean> {
  const ctx = getAudioContext();
  if (!ctx) return false;
  try {
    if (ctx.state !== "running") {
      await ctx.resume();
    }
    // Play a 1-frame silent buffer to satisfy Safari / WebKit unlock gesture requirements
    const buf = ctx.createBuffer(1, 1, ctx.sampleRate);
    const src = ctx.createBufferSource();
    src.buffer = buf;
    src.connect(ctx.destination);
    src.start(0);
    return ctx.state === "running";
  } catch {
    return false;
  }
}

export function invalidateCustomRingtoneCache(): void {
  if (cachedRingtoneUrl) {
    URL.revokeObjectURL(cachedRingtoneUrl);
  }
  cachedRingtoneUrl = null;
  cachedRingtoneKey = null;
}

export function stopAlarmSound(): void {
  if (activeAudioEl) {
    try {
      activeAudioEl.pause();
      activeAudioEl.currentTime = 0;
    } catch {
      // ignore pause errors
    }
    activeAudioEl = null;
  }
}

async function fetchCustomRingtoneUrl(cacheKey?: string): Promise<string | null> {
  if (cachedRingtoneUrl && (!cacheKey || cachedRingtoneKey === cacheKey)) {
    return cachedRingtoneUrl;
  }
  const token = getStoredToken();
  if (!token) return null;
  const resp = await fetch(`${API_BASE}/api/notifications/ringtone`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  if (!resp.ok) return null;
  const blob = await resp.blob();
  invalidateCustomRingtoneCache();
  cachedRingtoneUrl = URL.createObjectURL(blob);
  cachedRingtoneKey = cacheKey || "latest";
  return cachedRingtoneUrl;
}

function playSynthTone(sound: Exclude<AlarmSoundType, "custom">, volume: number): boolean {
  const ctx = getAudioContext();
  if (!ctx) return false;
  const clampedVol = Math.max(0.05, Math.min(1, volume));
  try {
    switch (sound) {
      case "horizon_bell":
        playTone(ctx, 523.25, 0.0, 0.7, clampedVol, "triangle");
        playTone(ctx, 659.25, 0.14, 0.65, clampedVol * 0.85, "sine");
        playTone(ctx, 783.99, 0.28, 0.85, clampedVol * 0.75, "sine");
        break;
      case "crisp_sonar":
        playTone(ctx, 1046.5, 0.0, 0.22, clampedVol, "sine");
        playTone(ctx, 1046.5, 0.34, 0.22, clampedVol, "sine");
        playTone(ctx, 1318.5, 0.68, 0.38, clampedVol * 0.9, "sine");
        break;
      case "gentle_rise":
        playTone(ctx, 392.0, 0.0, 0.36, clampedVol * 0.65, "sine");
        playTone(ctx, 493.88, 0.18, 0.36, clampedVol * 0.75, "sine");
        playTone(ctx, 587.33, 0.36, 0.42, clampedVol * 0.85, "sine");
        playTone(ctx, 783.99, 0.56, 0.62, clampedVol, "triangle");
        break;
      case "pulse_chime":
      default:
        playTone(ctx, 698.46, 0.0, 0.28, clampedVol, "sine");
        playTone(ctx, 880.0, 0.16, 0.34, clampedVol * 0.95, "triangle");
        playTone(ctx, 1046.5, 0.48, 0.46, clampedVol * 0.85, "sine");
        break;
    }
    return ctx.state === "running";
  } catch {
    return false;
  }
}

/**
 * Play either the user's uploaded custom ringtone or a built-in Web Audio chime.
 * Returns `false` if browser autoplay policies or missing audio assets prevented playback.
 */
export async function playAlarmSound(
  sound: AlarmSoundType = "pulse_chime",
  volume = 0.75,
  options?: { loop?: boolean; cacheKey?: string; onEnded?: () => void }
): Promise<boolean> {
  stopAlarmSound();
  const clampedVol = Math.max(0.05, Math.min(1, volume));

  if (sound === "custom") {
    try {
      const url = await fetchCustomRingtoneUrl(options?.cacheKey);
      if (!url) {
        return playSynthTone("pulse_chime", clampedVol);
      }
      const audio = new Audio(url);
      audio.volume = clampedVol;
      audio.loop = Boolean(options?.loop);
      audio.onended = () => {
        if (activeAudioEl === audio) {
          activeAudioEl = null;
        }
        options?.onEnded?.();
      };
      activeAudioEl = audio;
      await audio.play();
      return true;
    } catch {
      stopAlarmSound();
      return false;
    }
  }

  return playSynthTone(sound, clampedVol);
}

export function formatFileSize(bytes: number | null | undefined): string {
  if (!bytes || bytes <= 0) return "0 KB";
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(0)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}
