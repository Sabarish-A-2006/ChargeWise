"""ChargeWise AI — Standalone Offline macOS Battery Monitor Daemon.

Runs completely independently of the browser, website, and internet/network:
- Polls genuine MacBook battery hardware via pmset / ioreg / system_profiler
- Persists real readings & charging sessions straight to backend/chargewise.db
- Fires percentage alarms & target alerts directly via macOS afplay + osascript
- Re-fires snoozed alarms automatically without keeping any browser tab open
- Publishes live telemetry to ~/.chargewise/status.json for the native Menu Bar app
- Accepts local file-based commands from ~/.chargewise/control.json (zero TCP ports)
"""
from __future__ import annotations

import argparse
import fcntl
import json
import logging
import os
import signal
import subprocess
import sys
import threading
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.devices import _snapshot_to_reading_in
from app.core.logging import setup_logging
from app.database.base import Base
from app.database.session import SessionLocal, engine
from app.main import _ensure_sqlite_hardware_columns
import app.models  # noqa: F401
from app.models.device import Device
from app.models.notification import Notification, ScheduledReminder
from app.models.prediction import Prediction
from app.models.user import User, UserPreference
from app.services.battery_service import ingest_battery_reading
from app.services.desktop_alarm_service import desktop_alarm
from app.services.host_battery import read_connected_host_snapshot
from app.services.notification_service import get_or_create_preferences, run_scheduler_tick
from app.services.ringtone_service import resolve_ringtone_path

logger = logging.getLogger("chargewise.macos_daemon")

STATE_DIR = Path.home() / ".chargewise"
STATUS_FILE = STATE_DIR / "status.json"
CONTROL_FILE = STATE_DIR / "control.json"
LOCK_FILE = STATE_DIR / "daemon.lock"


def _ensure_state_dir() -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)


def _atomic_write_json(path: Path, payload: Dict[str, Any]) -> None:
    _ensure_state_dir()
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    tmp.replace(path)


def _find_or_create_local_device(db: Session, snap) -> Optional[tuple[User, Device]]:
    dev = db.scalar(
        select(Device)
        .where(Device.is_local_host.is_(True), Device.is_demo.is_(False))
        .order_by(Device.created_at.asc())
        .limit(1)
    )
    if dev is not None:
        user = db.get(User, dev.user_id)
        if user is not None:
            return user, dev

    user = db.scalar(select(User).order_by(User.created_at.asc()).limit(1))
    if user is None:
        # No web account exists yet — create a local offline profile with zero password login dependency
        logger.warning("No user profile in DB yet; create an account or wait until initialized.")
        return None

    dev = Device(
        user_id=user.id,
        name=(snap.device_name or snap.model_name or "My MacBook").strip(),
        device_type="laptop",
        os_platform=snap.os_platform,
        model_name=snap.model_name,
        target_percentage=80,
        is_demo=False,
        is_local_host=True,
        monitoring_enabled=True,
        polling_interval_seconds=15,
        agent_version="macos-daemon-1.0",
    )
    db.add(dev)
    db.commit()
    db.refresh(dev)
    return user, dev


def _get_active_alarm_notif(db: Session, user_id: str) -> Optional[Notification]:
    return db.scalar(
        select(Notification)
        .where(
            Notification.user_id == user_id,
            Notification.is_alarm.is_(True),
            Notification.status == "unread",
        )
        .order_by(Notification.created_at.desc())
        .limit(1)
    )


def _show_interactive_alarm_dialog(notif_id: str, title: str, message: str) -> None:
    """Display a non-blocking native macOS alert dialog so users can Stop or Snooze offline."""
    script = (
        "on run argv\n"
        "  try\n"
        '    set resp to display alert (item 1 of argv) message (item 2 of argv) as informational buttons {"Snooze 10m", "Snooze 5m", "Stop & Dismiss"} default button "Stop & Dismiss" giving up after 280\n'
        "    if gave up of resp then\n"
        '      return "timeout"\n'
        "    end if\n"
        "    return button returned of resp\n"
        "  on error\n"
        '    return "error"\n'
        "  end try\n"
        "end run"
    )
    try:
        proc = subprocess.run(
            ["osascript", "-e", script, title[:120], message[:240]],
            capture_output=True,
            text=True,
            timeout=295,
            check=False,
        )
        choice = (proc.stdout or "").strip()
        if choice == "Stop & Dismiss":
            _enqueue_action({"action": "dismiss_alarm", "notification_id": notif_id})
        elif choice == "Snooze 5m":
            _enqueue_action({"action": "snooze", "notification_id": notif_id, "minutes": 5})
        elif choice == "Snooze 10m":
            _enqueue_action({"action": "snooze", "notification_id": notif_id, "minutes": 10})
    except Exception as exc:
        logger.debug("Interactive macOS dialog skipped: %s", exc)


def _enqueue_action(cmd: Dict[str, Any]) -> None:
    _ensure_state_dir()
    _atomic_write_json(CONTROL_FILE, cmd)


def write_status_snapshot(db: Session, user: User, device: Device, prefs: UserPreference) -> Dict[str, Any]:
    alarms = list(
        db.scalars(
            select(ScheduledReminder)
            .where(ScheduledReminder.user_id == user.id)
            .order_by(ScheduledReminder.target_percentage.asc())
        ).all()
    )
    latest_pred = db.scalar(
        select(Prediction)
        .where(Prediction.device_id == device.id)
        .order_by(Prediction.created_at.desc())
        .limit(1)
    )
    active_alarm = _get_active_alarm_notif(db, user.id)
    other_devs = list(
        db.scalars(
            select(Device)
            .where(
                Device.user_id == user.id,
                Device.is_local_host.is_(False),
                Device.is_demo.is_(False),
            )
            .order_by(Device.last_seen_at.desc(), Device.created_at.desc())
        ).all()
    )

    payload: Dict[str, Any] = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "daemon_pid": os.getpid(),
        "mode": "offline_native_macos",
        "device_id": device.id,
        "device_name": device.name,
        "model_name": device.model_name,
        "os_platform": device.os_platform,
        "battery_percentage": device.last_battery_percentage,
        "is_charging": bool(device.last_is_charging),
        "power_plugged": bool(device.last_power_plugged),
        "fully_charged": bool(device.last_fully_charged),
        "battery_health_pct": device.last_battery_health_pct,
        "battery_condition": device.battery_condition,
        "cycle_count": device.last_cycle_count,
        "design_capacity_mah": device.design_capacity_mah,
        "full_charge_capacity_mah": device.full_charge_capacity_mah,
        "current_capacity_mah": device.current_capacity_mah,
        "voltage_mv": device.last_voltage_mv,
        "amperage_ma": device.last_amperage_ma,
        "power_watts": device.last_power_watts,
        "temperature_c": device.last_temperature_c,
        "time_remaining_minutes": device.last_time_remaining_minutes,
        "target_percentage": device.target_percentage,
        "prediction_eta_minutes": latest_pred.estimated_remaining_minutes if latest_pred else None,
        "prediction_state": latest_pred.prediction_state if latest_pred else None,
        "alarm_enabled": bool(prefs.alarm_enabled),
        "desktop_alarm_enabled": bool(prefs.desktop_alarm_enabled),
        "alarm_sound": prefs.alarm_sound,
        "alarm_volume": prefs.alarm_volume,
        "custom_alarm_filename": prefs.custom_alarm_filename,
        "percentage_alarms": [
            {
                "id": a.id,
                "label": a.label,
                "target_percentage": a.target_percentage,
                "is_active": bool(a.is_active),
                "device_id": a.device_id,
            }
            for a in alarms
        ],
        "active_alarm": (
            {
                "id": active_alarm.id,
                "title": active_alarm.title,
                "message": active_alarm.message,
                "ringing": desktop_alarm.is_playing,
            }
            if active_alarm
            else None
        ),
        "is_ringing": desktop_alarm.is_playing,
        "other_devices": [
            {
                "id": d.id,
                "name": d.name,
                "device_type": d.device_type,
                "os_platform": d.os_platform,
                "battery_percentage": d.last_battery_percentage,
                "is_charging": bool(d.last_is_charging),
                "power_plugged": bool(d.last_power_plugged),
                "battery_condition": d.battery_condition,
                "temperature_c": d.last_temperature_c,
                "target_percentage": d.target_percentage,
                "last_seen_at": d.last_seen_at.isoformat() if d.last_seen_at else None,
            }
            for d in other_devs
        ],
    }
    _atomic_write_json(STATUS_FILE, payload)
    return payload


def run_poll_cycle(db: Session, *, dialog_tracker: set[str], enable_dialog: bool = True) -> Optional[Dict[str, Any]]:
    snap = read_connected_host_snapshot()
    if snap is None:
        logger.warning("Host battery snapshot unavailable on this poll cycle.")
        return None

    pair = _find_or_create_local_device(db, snap)
    if pair is None:
        return None
    user, device = pair
    prefs = get_or_create_preferences(db, user.id)

    if device.monitoring_enabled:
        ingest_battery_reading(
            db,
            device,
            _snapshot_to_reading_in(snap),
            data_source="live",
            trigger_notifications=True,
        )
        db.refresh(device)

    # Also evaluate due snoozed alarms so snooze works offline without any browser
    run_scheduler_tick(db)

    # Spawn interactive macOS Stop/Snooze alert dialog when a new alarm rings natively
    if enable_dialog and desktop_alarm.is_playing:
        active = _get_active_alarm_notif(db, user.id)
        if active and active.id not in dialog_tracker:
            dialog_tracker.add(active.id)
            threading.Thread(
                target=_show_interactive_alarm_dialog,
                args=(active.id, active.title, active.message),
                daemon=True,
                name="chargewise-alarm-dialog",
            ).start()

    return write_status_snapshot(db, user, device, prefs)


def process_control_command(db: Session, dialog_tracker: set[str]) -> bool:
    if not CONTROL_FILE.exists():
        return False
    try:
        raw = CONTROL_FILE.read_text(encoding="utf-8")
        CONTROL_FILE.unlink(missing_ok=True)
        cmd = json.loads(raw)
    except Exception as exc:
        logger.warning("Invalid control command ignored: %s", exc)
        return False

    action = str(cmd.get("action", "")).strip()
    dev = db.scalar(
        select(Device)
        .where(Device.is_local_host.is_(True), Device.is_demo.is_(False))
        .order_by(Device.created_at.asc())
        .limit(1)
    )
    if dev is None:
        return False
    user = db.get(User, dev.user_id)
    if user is None:
        return False
    prefs = get_or_create_preferences(db, user.id)

    if action == "stop_alarm":
        desktop_alarm.stop()
        logger.info("Stopped ringing alarm via local control command.")
    elif action == "dismiss_alarm":
        desktop_alarm.stop()
        nid = cmd.get("notification_id")
        notif = db.get(Notification, nid) if nid else _get_active_alarm_notif(db, user.id)
        if notif and notif.user_id == user.id:
            notif.status = "dismissed"
            notif.dismissed_at = datetime.now(timezone.utc)
            notif.snoozed_until = None
            dialog_tracker.discard(notif.id)
            db.commit()
    elif action == "snooze":
        desktop_alarm.stop()
        minutes = max(1, min(120, int(cmd.get("minutes", 5))))
        nid = cmd.get("notification_id")
        notif = db.get(Notification, nid) if nid else _get_active_alarm_notif(db, user.id)
        if notif and notif.user_id == user.id:
            notif.status = "snoozed"
            notif.snoozed_until = datetime.now(timezone.utc) + timedelta(minutes=minutes)
            dialog_tracker.discard(notif.id)
            db.commit()
            desktop_alarm.send_native_notification(
                "ChargeWise Alarm Snoozed",
                f"Will remind you again in {minutes} minute(s).",
            )
    elif action == "set_target":
        pct = max(50, min(100, int(cmd.get("target_percentage", 80))))
        dev.target_percentage = pct
        db.commit()
        desktop_alarm.send_native_notification(
            "ChargeWise Target Updated",
            f"{dev.name} target percentage set to {pct}%.",
        )
    elif action == "toggle_mute":
        prefs.alarm_enabled = not prefs.alarm_enabled
        if not prefs.alarm_enabled:
            desktop_alarm.stop()
        db.commit()
    elif action == "test_alarm":
        custom_path = resolve_ringtone_path(prefs.custom_alarm_storage_key) if prefs.alarm_sound == "custom" else None
        res = desktop_alarm.play_alarm(
            notification_id="manual-test",
            sound=prefs.alarm_sound,
            volume=prefs.alarm_volume,
            custom_path=custom_path,
            loop=True,
        )
        desktop_alarm.send_native_notification(
            "ChargeWise Test Alarm",
            f"Playing {prefs.custom_alarm_filename or prefs.alarm_sound} natively on macOS.",
        )
        logger.info("Manual test alarm result: %s", res)
    elif action == "add_alarm":
        pct = max(10, min(100, int(cmd.get("target_percentage", 80))))
        label = str(cmd.get("label") or f"Unplug at {pct}%").strip()[:120]
        db.add(
            ScheduledReminder(
                user_id=user.id,
                device_id=dev.id,
                label=label,
                target_percentage=pct,
                is_active=True,
            )
        )
        db.commit()
    elif action == "toggle_alarm_item":
        aid = str(cmd.get("alarm_id", ""))
        item = db.scalar(select(ScheduledReminder).where(ScheduledReminder.id == aid, ScheduledReminder.user_id == user.id))
        if item:
            item.is_active = not item.is_active
            if item.is_active:
                item.triggered_state = {}
            db.commit()
    elif action == "delete_alarm":
        aid = str(cmd.get("alarm_id", ""))
        item = db.scalar(select(ScheduledReminder).where(ScheduledReminder.id == aid, ScheduledReminder.user_id == user.id))
        if item:
            db.delete(item)
            db.commit()
    elif action == "poll_now":
        run_poll_cycle(db, dialog_tracker=dialog_tracker, enable_dialog=True)
        return True

    write_status_snapshot(db, user, dev, prefs)
    return True


def run_daemon(interval_seconds: int = 15, once: bool = False) -> int:
    _ensure_state_dir()
    Base.metadata.create_all(bind=engine)
    _ensure_sqlite_hardware_columns()

    lock_fp = open(LOCK_FILE, "w", encoding="utf-8")
    try:
        fcntl.flock(lock_fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        logger.info("Another ChargeWise macOS daemon instance is already running.")
        return 0
    lock_fp.write(str(os.getpid()))
    lock_fp.flush()

    stop = False

    def _on_signal(_sig, _frame):
        nonlocal stop
        logger.info("Stopping ChargeWise macOS daemon...")
        stop = True
        desktop_alarm.stop()

    signal.signal(signal.SIGTERM, _on_signal)
    signal.signal(signal.SIGINT, _on_signal)

    logger.info("ChargeWise AI Offline macOS Monitor started (interval=%ds, no network/browser required)", interval_seconds)
    dialog_tracker: set[str] = set()
    next_poll = 0.0

    try:
        while not stop:
            now_mono = time.monotonic()
            db = SessionLocal()
            try:
                process_control_command(db, dialog_tracker)
                if now_mono >= next_poll:
                    status = run_poll_cycle(db, dialog_tracker=dialog_tracker, enable_dialog=(not once))
                    if status:
                        logger.info(
                            "Poll: %s | %.0f%% | plugged=%s | charging=%s | health=%s | cycles=%s",
                            status["device_name"],
                            status["battery_percentage"] or 0,
                            status["power_plugged"],
                            status["is_charging"],
                            status["battery_health_pct"],
                            status["cycle_count"],
                        )
                    next_poll = now_mono + interval_seconds
            except Exception as exc:
                logger.exception("Daemon loop error: %s", exc)
            finally:
                db.close()

            if once:
                return 0
            time.sleep(0.5)
    finally:
        desktop_alarm.stop()
        lock_fp.close()
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="ChargeWise AI Standalone Offline macOS Battery Daemon")
    parser.add_argument("--interval", type=int, default=15, help="Polling interval in seconds (default: 15)")
    parser.add_argument("--once", action="store_true", help="Poll once, write ~/.chargewise/status.json, and exit")
    parser.add_argument("--status", action="store_true", help="Print current ~/.chargewise/status.json")
    parser.add_argument("--stop-alarm", action="store_true", help="Stop any ringing alarm")
    args = parser.parse_args()

    setup_logging(debug=False)
    if args.status:
        if STATUS_FILE.exists():
            print(STATUS_FILE.read_text(encoding="utf-8"))
        else:
            print(json.dumps({"error": "Daemon has not written status yet."}))
        return
    if args.stop_alarm:
        _enqueue_action({"action": "stop_alarm"})
        print("Sent stop_alarm command.")
        return

    sys.exit(run_daemon(interval_seconds=max(5, min(300, args.interval)), once=args.once))


if __name__ == "__main__":
    main()
