"""Native OS desktop alarm playback and notification service.

Solves browser autoplay and background/locked-tab throttling by playing alarms
directly through the local operating system's audio engine (e.g., macOS `afplay`
+ `osascript` notifications) when ChargeWise AI runs on the user's computer.

All subprocess calls use strict argument arrays (never `shell=True`) and stop
automatically on Dismiss/Snooze/Stop or after a 5-minute safety timeout.
"""
from __future__ import annotations

import logging
import platform
import shutil
import subprocess
import threading
import time
from pathlib import Path
from typing import Any, Dict, Optional

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_MAC_SOUNDS: Dict[str, str] = {
    "pulse_chime": "/System/Library/Sounds/Glass.aiff",
    "horizon_bell": "/System/Library/Sounds/Hero.aiff",
    "crisp_sonar": "/System/Library/Sounds/Ping.aiff",
    "gentle_rise": "/System/Library/Sounds/Submarine.aiff",
}

_AFPLAY_EXTS = {".mp3", ".wav", ".m4a", ".aac", ".flac", ".aiff", ".aif", ".caf"}
_MAX_LOOP_SECONDS = 300.0  # Safety cap so unattended devices don't ring indefinitely


class DesktopAlarmController:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._proc: Optional[subprocess.Popen] = None
        self._thread: Optional[threading.Thread] = None
        self._active_notification_id: Optional[str] = None

    def capabilities(self) -> Dict[str, Any]:
        settings = get_settings()
        system = platform.system()
        if not settings.ENABLE_DESKTOP_AUDIO:
            return {
                "available": False,
                "platform": system,
                "player": None,
                "notifier": None,
                "native_formats": [],
                "reason": "Desktop audio disabled by server configuration.",
            }

        if system == "Darwin":
            player = shutil.which("afplay")
            notifier = shutil.which("osascript")
            return {
                "available": bool(player),
                "platform": "macOS",
                "player": "afplay" if player else None,
                "notifier": "osascript" if notifier else None,
                "native_formats": ["MP3", "WAV", "M4A", "AAC", "FLAC", "AIFF"],
                "reason": None if player else "macOS afplay utility not found.",
            }

        if system == "Linux":
            player = shutil.which("paplay") or shutil.which("aplay")
            notifier = shutil.which("notify-send")
            return {
                "available": bool(player),
                "platform": "Linux",
                "player": Path(player).name if player else None,
                "notifier": "notify-send" if notifier else None,
                "native_formats": ["WAV", "OGG"] if (player and "paplay" in player) else (["WAV"] if player else []),
                "reason": None if player else "No native audio player (paplay/aplay) found.",
            }

        if system == "Windows":
            return {
                "available": True,
                "platform": "Windows",
                "player": "powershell-winsound",
                "notifier": None,
                "native_formats": ["WAV"],
                "reason": None,
            }

        return {
            "available": False,
            "platform": system,
            "player": None,
            "notifier": None,
            "native_formats": [],
            "reason": f"Unsupported OS for native playback: {system}",
        }

    def send_native_notification(self, title: str, message: str) -> Dict[str, Any]:
        caps = self.capabilities()
        if not caps.get("notifier"):
            return {"attempted": False, "sent": False, "reason": "No native notifier"}

        system = platform.system()
        try:
            if system == "Darwin":
                # Pass text via argv so arbitrary quotes or characters are completely safe
                script = (
                    "on run argv\n"
                    "  display notification (item 2 of argv) with title (item 1 of argv)\n"
                    "end run"
                )
                proc = subprocess.run(
                    ["osascript", "-e", script, title[:120], message[:240]],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                return {"attempted": True, "sent": proc.returncode == 0}

            if system == "Linux":
                proc = subprocess.run(
                    ["notify-send", title[:120], message[:240]],
                    capture_output=True,
                    text=True,
                    timeout=5,
                    check=False,
                )
                return {"attempted": True, "sent": proc.returncode == 0}
        except Exception as exc:
            logger.debug("Native notification failed: %s", exc)
            return {"attempted": True, "sent": False, "error": str(exc)}
        return {"attempted": False, "sent": False}

    def _resolve_audio_command(
        self,
        sound: str,
        volume: float,
        custom_path: Optional[Path],
    ) -> tuple[Optional[list[str]], Optional[str]]:
        system = platform.system()
        vol = max(0.05, min(1.0, float(volume)))

        if system == "Darwin":
            afplay = shutil.which("afplay")
            if not afplay:
                return None, "afplay unavailable"
            if sound == "custom" and custom_path and custom_path.exists():
                ext = custom_path.suffix.lower()
                if ext in _AFPLAY_EXTS:
                    return [afplay, "-v", f"{vol:.2f}", str(custom_path)], None
                # Honest fallback for OGG/WebM which afplay cannot decode natively
                fallback = Path(_MAC_SOUNDS["pulse_chime"])
                if fallback.exists():
                    return (
                        [afplay, "-v", f"{vol:.2f}", str(fallback)],
                        f"macOS afplay does not decode {ext.upper()} natively; played system chime instead.",
                    )
            mac_sound = Path(_MAC_SOUNDS.get(sound, _MAC_SOUNDS["pulse_chime"]))
            if mac_sound.exists():
                return [afplay, "-v", f"{vol:.2f}", str(mac_sound)], None
            return None, "macOS system sound not found"

        if system == "Linux":
            paplay = shutil.which("paplay")
            aplay = shutil.which("aplay")
            if custom_path and custom_path.exists():
                ext = custom_path.suffix.lower()
                if paplay and ext in (".wav", ".ogg", ".flac"):
                    return [paplay, str(custom_path)], None
                if aplay and ext == ".wav":
                    return [aplay, str(custom_path)], None
            return None, "No compatible Linux audio player for this format"

        if system == "Windows" and custom_path and custom_path.exists() and custom_path.suffix.lower() == ".wav":
            ps_script = f"(New-Object Media.SoundPlayer '{str(custom_path).replace(chr(39), chr(39)*2)}').PlaySync()"
            return ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script], None

        return None, "No native audio player available"

    def play_alarm(
        self,
        *,
        notification_id: str,
        sound: str,
        volume: float = 0.75,
        custom_path: Optional[Path] = None,
        loop: bool = True,
    ) -> Dict[str, Any]:
        caps = self.capabilities()
        if not caps.get("available"):
            return {"attempted": False, "played": False, "reason": caps.get("reason")}

        cmd, note = self._resolve_audio_command(sound, volume, custom_path)
        if not cmd:
            return {"attempted": False, "played": False, "reason": note}

        # Stop any previously ringing desktop alarm cleanly
        self.stop()

        stop_event = threading.Event()
        with self._lock:
            self._stop_event = stop_event
            self._active_notification_id = notification_id

        # Play up to 3 chimes for built-in short tones, or loop custom ringtone until stopped/cap
        max_loops = 1000 if (loop and sound == "custom") else (3 if loop else 1)

        def _worker() -> None:
            started = time.monotonic()
            for _ in range(max_loops):
                if stop_event.is_set() or (time.monotonic() - started) >= _MAX_LOOP_SECONDS:
                    break
                try:
                    proc = subprocess.Popen(
                        cmd,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                    )
                    with self._lock:
                        if self._stop_event is stop_event:
                            self._proc = proc
                    while proc.poll() is None:
                        if stop_event.wait(0.15):
                            proc.terminate()
                            try:
                                proc.wait(timeout=1.5)
                            except subprocess.TimeoutExpired:
                                proc.kill()
                            return
                except Exception as exc:
                    logger.debug("Desktop alarm playback failed: %s", exc)
                    break
                if sound != "custom" and stop_event.wait(0.55):
                    break
            with self._lock:
                if self._stop_event is stop_event:
                    self._proc = None
                    self._active_notification_id = None

        t = threading.Thread(target=_worker, name="chargewise-desktop-alarm", daemon=True)
        with self._lock:
            self._thread = t
        t.start()

        result: Dict[str, Any] = {"attempted": True, "played": True, "player": caps.get("player")}
        if note:
            result["note"] = note
        return result

    @property
    def is_playing(self) -> bool:
        with self._lock:
            return self._proc is not None and self._proc.poll() is None

    def stop(self) -> bool:
        with self._lock:
            was_active = self._proc is not None or self._active_notification_id is not None
            self._stop_event.set()
            proc = self._proc
            self._proc = None
            self._active_notification_id = None
        if proc is not None and proc.poll() is None:
            try:
                proc.terminate()
                proc.wait(timeout=1.5)
            except Exception:
                try:
                    proc.kill()
                except Exception:
                    pass
        return was_active


desktop_alarm = DesktopAlarmController()
