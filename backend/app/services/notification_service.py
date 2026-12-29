from __future__ import annotations

import logging
import smtplib
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from typing import Any, Dict, Optional

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models.device import Device
from app.models.notification import Notification, ScheduledReminder
from app.models.user import PushSubscription, User, UserPreference
from app.services.desktop_alarm_service import desktop_alarm
from app.services.prediction_service import ensure_utc
from app.services.ringtone_service import resolve_ringtone_path
from app.websocket.manager import ws_manager

logger = logging.getLogger(__name__)

ALERT_TYPE_PREF_MAP = {
    "charging_complete": "alert_completion",
    "charging_almost_complete": "alert_almost_complete",
    "battery_disconnected": "alert_disconnected",
    "device_connection_lost": "alert_connection_lost",
    "unusual_charging_behavior": "alert_unusual_behavior",
    "scheduled_reminder": "alert_scheduled_reminder",
}


def get_or_create_preferences(db: Session, user_id: str) -> UserPreference:
    prefs = db.scalar(select(UserPreference).where(UserPreference.user_id == user_id))
    if prefs is None:
        prefs = UserPreference(user_id=user_id)
        db.add(prefs)
        db.flush()
    return prefs


def _send_email_smtp(to_email: str, subject: str, body: str) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.smtp_configured:
        return {"attempted": False, "sent": False, "reason": "SMTP not configured"}
    try:
        msg = EmailMessage()
        msg["Subject"] = f"[ChargeWise AI] {subject}"
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=8) as server:
            if settings.SMTP_USE_TLS:
                server.starttls()
            if settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            server.send_message(msg)
        return {"attempted": True, "sent": True}
    except Exception as exc:
        logger.warning("SMTP dispatch failed: %s", exc)
        return {"attempted": True, "sent": False, "error": str(exc)}


def _send_telegram(chat_id: str, title: str, message: str) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.telegram_configured:
        return {"attempted": False, "sent": False, "reason": "Telegram bot token not configured"}
    if not chat_id:
        return {"attempted": False, "sent": False, "reason": "Missing chat_id"}
    try:
        url = f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage"
        resp = httpx.post(url, json={"chat_id": chat_id, "text": f"{title}\n\n{message}"}, timeout=8.0)
        ok = resp.status_code == 200
        return {"attempted": True, "sent": ok, "status_code": resp.status_code}
    except Exception as exc:
        logger.warning("Telegram dispatch failed: %s", exc)
        return {"attempted": True, "sent": False, "error": str(exc)}


def _send_web_push(db: Session, user_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    settings = get_settings()
    if not settings.web_push_configured:
        return {"attempted": False, "sent": 0, "reason": "VAPID keys not configured"}

    subs = db.scalars(
        select(PushSubscription).where(PushSubscription.user_id == user_id, PushSubscription.is_active.is_(True))
    ).all()
    if not subs:
        return {"attempted": False, "sent": 0, "reason": "No active push subscriptions"}

    try:
        import json
        from pywebpush import WebPushException, webpush
    except ImportError:
        return {"attempted": False, "sent": 0, "reason": "pywebpush not installed"}

    sent = 0
    for sub in subs:
        try:
            webpush(
                subscription_info={
                    "endpoint": sub.endpoint,
                    "keys": {"p256dh": sub.p256dh, "auth": sub.auth},
                },
                data=json.dumps(payload),
                vapid_private_key=settings.VAPID_PRIVATE_KEY,
                vapid_claims={"sub": settings.VAPID_SUBJECT},
            )
            sent += 1
        except WebPushException as exc:
            if getattr(getattr(exc, "response", None), "status_code", None) in (404, 410):
                sub.is_active = False
            logger.debug("Web push delivery error: %s", exc)
        except Exception as exc:
            logger.debug("Web push delivery error: %s", exc)
    return {"attempted": True, "sent": sent, "subscriptions": len(subs)}


def create_notification(
    db: Session,
    *,
    user_id: str,
    notification_type: str,
    title: str,
    message: str,
    severity: str = "info",
    device_id: Optional[str] = None,
    session_id: Optional[str] = None,
    is_alarm: bool = False,
    scheduled_for: Optional[datetime] = None,
    is_demo: bool = False,
    force: bool = False,
) -> Optional[Notification]:
    prefs = get_or_create_preferences(db, user_id)
    pref_attr = ALERT_TYPE_PREF_MAP.get(notification_type)
    if not force and pref_attr and not getattr(prefs, pref_attr, True):
        return None

    now = datetime.now(timezone.utc)
    sched = ensure_utc(scheduled_for) or now

    notif = Notification(
        user_id=user_id,
        device_id=device_id,
        session_id=session_id,
        notification_type=notification_type,
        severity=severity,
        title=title,
        message=message,
        status="unread",
        is_alarm=bool(is_alarm and (prefs.alarm_enabled or force)),
        alarm_sound=prefs.alarm_sound if is_alarm else None,
        scheduled_for=sched,
        is_demo=is_demo,
    )
    db.add(notif)
    db.flush()

    if sched <= now + timedelta(seconds=2):
        dispatch_notification(db, notif, prefs=prefs)
    return notif


def serialize_notification(notif: Notification, device_name: Optional[str] = None) -> Dict[str, Any]:
    return {
        "id": notif.id,
        "device_id": notif.device_id,
        "device_name": device_name,
        "session_id": notif.session_id,
        "notification_type": notif.notification_type,
        "severity": notif.severity,
        "title": notif.title,
        "message": notif.message,
        "status": notif.status,
        "is_alarm": notif.is_alarm,
        "alarm_sound": notif.alarm_sound,
        "snoozed_until": ensure_utc(notif.snoozed_until).isoformat() if notif.snoozed_until else None,
        "scheduled_for": ensure_utc(notif.scheduled_for).isoformat() if notif.scheduled_for else None,
        "dispatched_at": ensure_utc(notif.dispatched_at).isoformat() if notif.dispatched_at else None,
        "read_at": ensure_utc(notif.read_at).isoformat() if notif.read_at else None,
        "dismissed_at": ensure_utc(notif.dismissed_at).isoformat() if notif.dismissed_at else None,
        "delivery_channels": notif.delivery_channels,
        "is_demo": notif.is_demo,
        "created_at": ensure_utc(notif.created_at).isoformat() if notif.created_at else None,
    }


def dispatch_notification(db: Session, notif: Notification, prefs: Optional[UserPreference] = None) -> None:
    if prefs is None:
        prefs = get_or_create_preferences(db, notif.user_id)
    user = db.get(User, notif.user_id)
    device_name = None
    if notif.device_id:
        dev = db.get(Device, notif.device_id)
        device_name = dev.name if dev else None

    channels: Dict[str, Any] = {"in_app": {"sent": bool(prefs.in_app_enabled)}}
    if prefs.browser_push_enabled:
        channels["web_push"] = _send_web_push(
            db,
            notif.user_id,
            {
                "id": notif.id,
                "title": notif.title,
                "body": notif.message,
                "is_alarm": notif.is_alarm,
                "alarm_sound": notif.alarm_sound,
                "device_id": notif.device_id,
            },
        )
    if prefs.email_enabled and user:
        channels["email"] = _send_email_smtp(user.email, notif.title, notif.message)
    if prefs.telegram_enabled and prefs.telegram_chat_id:
        channels["telegram"] = _send_telegram(prefs.telegram_chat_id, notif.title, notif.message)

    desktop_played = False
    if prefs.desktop_alarm_enabled:
        if notif.is_alarm:
            channels["desktop_notification"] = desktop_alarm.send_native_notification(notif.title, notif.message)
        if notif.is_alarm and prefs.alarm_enabled:
            chosen_sound = notif.alarm_sound or prefs.alarm_sound
            custom_path = resolve_ringtone_path(prefs.custom_alarm_storage_key) if chosen_sound == "custom" else None
            audio_res = desktop_alarm.play_alarm(
                notification_id=notif.id,
                sound=chosen_sound,
                volume=prefs.alarm_volume,
                custom_path=custom_path,
                loop=True,
            )
            channels["desktop_audio"] = audio_res
            desktop_played = bool(audio_res.get("played"))

    notif.dispatched_at = datetime.now(timezone.utc)
    notif.delivery_channels = channels
    db.flush()

    ws_manager.broadcast_from_thread(
        notif.user_id,
        {
            "type": "notification",
            "notification": serialize_notification(notif, device_name=device_name),
            # Avoid double-echo when native OS audio is already ringing through speakers
            "play_alarm": bool(notif.is_alarm and prefs.alarm_enabled and not desktop_played),
            "desktop_alarm_active": desktop_played,
            "alarm_sound": notif.alarm_sound or prefs.alarm_sound,
            "alarm_volume": prefs.alarm_volume,
        },
    )


def run_scheduler_tick(db: Session, now: Optional[datetime] = None) -> Dict[str, int]:
    """Backend scheduler job: dispatches due/snoozed alarms, checks stale devices, and triggers reminders."""
    ref_now = ensure_utc(now) or datetime.now(timezone.utc)
    settings = get_settings()
    stats = {"dispatched": 0, "snooze_fired": 0, "connection_lost": 0, "reminders_fired": 0}

    # 1. Dispatch scheduled notifications whose time arrived
    pending = db.scalars(
        select(Notification).where(
            Notification.dispatched_at.is_(None),
            Notification.status != "dismissed",
            Notification.scheduled_for <= ref_now,
        )
    ).all()
    for notif in pending:
        dispatch_notification(db, notif)
        stats["dispatched"] += 1

    # 2. Re-fire snoozed alarms whose snooze period elapsed
    snoozed = db.scalars(
        select(Notification).where(
            Notification.status == "snoozed",
            Notification.snoozed_until.is_not(None),
            Notification.snoozed_until <= ref_now,
        )
    ).all()
    for notif in snoozed:
        notif.status = "unread"
        notif.snoozed_until = None
        notif.dispatched_at = None
        dispatch_notification(db, notif)
        stats["snooze_fired"] += 1

    # 3. Detect connection lost on non-demo live devices
    devices = db.scalars(
        select(Device).where(
            Device.is_demo.is_(False),
            Device.monitoring_enabled.is_(True),
            Device.last_seen_at.is_not(None),
        )
    ).all()
    for dev in devices:
        last_seen = ensure_utc(dev.last_seen_at)
        if not last_seen:
            continue
        timeout_sec = max(settings.STALE_DEVICE_MINUTES * 60, dev.polling_interval_seconds * 4)
        if (ref_now - last_seen).total_seconds() > timeout_sec:
            notified_at = ensure_utc(dev.connection_lost_notified_at)
            # Only alert once per outage window (until the device reports again)
            if notified_at is None or notified_at < last_seen:
                dev.connection_lost_notified_at = ref_now
                create_notification(
                    db,
                    user_id=dev.user_id,
                    device_id=dev.id,
                    notification_type="device_connection_lost",
                    severity="warning",
                    title=f"Connection lost: {dev.name}",
                    message=f"No telemetry received from {dev.name} since {last_seen.strftime('%H:%M UTC')}. Verify the desktop agent is running.",
                    is_alarm=False,
                    is_demo=False,
                )
                stats["connection_lost"] += 1

    # Clock-based UTC timers removed: percentage-based charging alarms are evaluated
    # immediately whenever a battery reading arrives in battery_service.ingest_battery_reading.
    db.commit()
    return stats
