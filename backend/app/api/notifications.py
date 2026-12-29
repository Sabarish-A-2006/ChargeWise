from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_device
from app.core.config import get_settings
from app.database.session import get_db
from app.models.device import Device
from app.models.notification import Notification, ScheduledReminder
from app.models.user import PushSubscription, User
from app.schemas.auth import UserPreferenceOut
from app.schemas.common import MessageResponse
from app.schemas.notification import (
    NotificationOut,
    NotificationPatch,
    PushConfigResponse,
    PushSubscriptionIn,
    ScheduledReminderCreate,
    ScheduledReminderOut,
    ScheduledReminderUpdate,
    TestAlarmRequest,
)
from app.services.desktop_alarm_service import desktop_alarm
from app.services.notification_service import create_notification, get_or_create_preferences
from app.services.ringtone_service import delete_ringtone_file, resolve_ringtone_path, save_custom_ringtone

router = APIRouter(prefix="/api/notifications", tags=["Notifications & Alarms"])


def _device_name_map(db: Session, user_id: str) -> dict[str, str]:
    devs = db.scalars(select(Device).where(Device.user_id == user_id)).all()
    return {d.id: d.name for d in devs}


@router.get("/push-config", response_model=PushConfigResponse)
def get_push_config():
    settings = get_settings()
    caps = desktop_alarm.capabilities()
    return PushConfigResponse(
        web_push_configured=settings.web_push_configured,
        vapid_public_key=settings.VAPID_PUBLIC_KEY if settings.web_push_configured else None,
        smtp_configured=settings.smtp_configured,
        telegram_configured=settings.telegram_configured,
        desktop_alarm_available=bool(caps.get("available")),
        desktop_alarm_platform=caps.get("platform"),
        desktop_alarm_player=caps.get("player"),
        desktop_notifier_available=bool(caps.get("notifier")),
        desktop_alarm_formats=list(caps.get("native_formats") or []),
        desktop_alarm_reason=caps.get("reason"),
        note=(
            "Native OS desktop playback plays alarms directly through system speakers even when the browser tab is closed or locked. "
            "Browser-only audio depends on tab autoplay permission; email/Telegram/Web Push require server env configuration."
        ),
    )


@router.post("/stop-desktop-alarm", response_model=MessageResponse)
def stop_desktop_alarm_endpoint(_user: User = Depends(get_current_user)):
    stopped = desktop_alarm.stop()
    return MessageResponse(message="Desktop alarm stopped." if stopped else "No desktop alarm was active.")


@router.post("/push-subscribe", response_model=MessageResponse)
def register_push_subscription(
    payload: PushSubscriptionIn,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    existing = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == payload.endpoint))
    if existing:
        existing.user_id = user.id
        existing.p256dh = payload.p256dh
        existing.auth = payload.auth
        existing.user_agent = payload.user_agent
        existing.is_active = True
    else:
        db.add(
            PushSubscription(
                user_id=user.id,
                endpoint=payload.endpoint,
                p256dh=payload.p256dh,
                auth=payload.auth,
                user_agent=payload.user_agent,
                is_active=True,
            )
        )
    db.commit()
    return MessageResponse(message="Web Push subscription saved.")


@router.get("/reminders", response_model=List[ScheduledReminderOut])
def list_reminders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    dev_map = _device_name_map(db, user.id)
    rows = list(
        db.scalars(
            select(ScheduledReminder)
            .where(ScheduledReminder.user_id == user.id)
            .order_by(ScheduledReminder.target_percentage.asc(), ScheduledReminder.created_at.desc())
        ).all()
    )
    out = []
    for r in rows:
        item = ScheduledReminderOut.model_validate(r)
        item.device_name = dev_map.get(r.device_id) if r.device_id else None
        out.append(item)
    return out


@router.post("/reminders", response_model=ScheduledReminderOut, status_code=status.HTTP_201_CREATED)
def create_reminder(
    payload: ScheduledReminderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev_name = None
    if payload.device_id:
        dev = get_owned_device(payload.device_id, user, db)
        dev_name = dev.name
    days = sorted({d for d in payload.days_of_week if 0 <= d <= 6}) or [0, 1, 2, 3, 4, 5, 6]
    rem = ScheduledReminder(
        user_id=user.id,
        device_id=payload.device_id,
        label=payload.label.strip(),
        reminder_hour=payload.reminder_hour,
        reminder_minute=payload.reminder_minute,
        days_of_week=days,
        target_percentage=payload.target_percentage,
        is_active=payload.is_active,
    )
    db.add(rem)
    db.commit()
    db.refresh(rem)
    out = ScheduledReminderOut.model_validate(rem)
    out.device_name = dev_name
    return out


@router.patch("/reminders/{reminder_id}", response_model=ScheduledReminderOut)
def update_reminder(
    reminder_id: str,
    payload: ScheduledReminderUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rem = db.scalar(
        select(ScheduledReminder).where(
            ScheduledReminder.id == reminder_id,
            ScheduledReminder.user_id == user.id,
        )
    )
    if rem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    updates = payload.model_dump(exclude_unset=True)
    if "days_of_week" in updates and updates["days_of_week"] is not None:
        updates["days_of_week"] = sorted({d for d in updates["days_of_week"] if 0 <= d <= 6})
    for k, v in updates.items():
        setattr(rem, k, v)
    # Re-arm if target percentage changed or alarm was re-enabled
    if "target_percentage" in updates or updates.get("is_active") is True:
        rem.triggered_state = {}
    db.commit()
    db.refresh(rem)
    dev_map = _device_name_map(db, user.id)
    out = ScheduledReminderOut.model_validate(rem)
    out.device_name = dev_map.get(rem.device_id) if rem.device_id else None
    return out


@router.delete("/reminders/{reminder_id}", response_model=MessageResponse)
def delete_reminder(
    reminder_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rem = db.scalar(
        select(ScheduledReminder).where(
            ScheduledReminder.id == reminder_id,
            ScheduledReminder.user_id == user.id,
        )
    )
    if rem is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Reminder not found.")
    db.delete(rem)
    db.commit()
    return MessageResponse(message="Scheduled reminder removed.")


@router.post("/ringtone", response_model=UserPreferenceOut)
async def upload_custom_ringtone(
    file: UploadFile = File(...),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Upload a preferred custom alarm ringtone (MP3, WAV, OGG, M4A, AAC, FLAC, WebM; max 10 MB)."""
    prefs = get_or_create_preferences(db, user.id)
    await save_custom_ringtone(user.id, file, prefs)
    db.commit()
    db.refresh(prefs)
    return UserPreferenceOut.model_validate(prefs)


@router.get("/ringtone")
def download_custom_ringtone(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Stream the authenticated user's uploaded custom alarm ringtone."""
    prefs = get_or_create_preferences(db, user.id)
    if not prefs.custom_alarm_storage_key:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No custom ringtone uploaded.")
    path = resolve_ringtone_path(prefs.custom_alarm_storage_key)
    if path is None or not path.exists():
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Custom ringtone file not found.")
    return FileResponse(
        path=path,
        media_type=prefs.custom_alarm_mime or "application/octet-stream",
        headers={"Cache-Control": "private, max-age=300"},
    )


@router.delete("/ringtone", response_model=UserPreferenceOut)
def remove_custom_ringtone(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove the user's custom ringtone and fall back to Pulse Chime if it was selected."""
    prefs = get_or_create_preferences(db, user.id)
    if prefs.custom_alarm_storage_key:
        delete_ringtone_file(prefs.custom_alarm_storage_key)
    prefs.custom_alarm_filename = None
    prefs.custom_alarm_storage_key = None
    prefs.custom_alarm_mime = None
    prefs.custom_alarm_size_bytes = None
    if prefs.alarm_sound == "custom":
        prefs.alarm_sound = "pulse_chime"
    db.commit()
    db.refresh(prefs)
    return UserPreferenceOut.model_validate(prefs)


@router.post("/test-alarm", response_model=NotificationOut, status_code=status.HTTP_201_CREATED)
def send_test_alarm(
    payload: TestAlarmRequest = TestAlarmRequest(),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    dev_name = None
    if payload.device_id:
        dev = get_owned_device(payload.device_id, user, db)
        dev_name = dev.name
    notif = create_notification(
        db,
        user_id=user.id,
        device_id=payload.device_id,
        notification_type="charging_complete",
        severity="info",
        title=payload.title,
        message=payload.message,
        is_alarm=True,
        force=True,
    )
    assert notif is not None
    db.commit()
    db.refresh(notif)
    out = NotificationOut.model_validate(notif)
    out.device_name = dev_name
    return out


@router.post("/read-all", response_model=MessageResponse)
def mark_all_read(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    rows = db.scalars(
        select(Notification).where(Notification.user_id == user.id, Notification.status == "unread")
    ).all()
    for n in rows:
        n.status = "read"
        n.read_at = now
    db.commit()
    return MessageResponse(message=f"Marked {len(rows)} notification(s) as read.")


@router.get("", response_model=List[NotificationOut])
def list_notifications(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    notification_type: Optional[str] = None,
    limit: int = Query(default=60, ge=1, le=200),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    conditions = [Notification.user_id == user.id]
    if status_filter and status_filter != "all":
        conditions.append(Notification.status == status_filter)
    if notification_type and notification_type != "all":
        conditions.append(Notification.notification_type == notification_type)

    rows = list(
        db.scalars(
            select(Notification)
            .where(*conditions)
            .order_by(Notification.created_at.desc())
            .limit(limit)
        ).all()
    )
    dev_map = _device_name_map(db, user.id)
    out = []
    for n in rows:
        item = NotificationOut.model_validate(n)
        item.device_name = dev_map.get(n.device_id) if n.device_id else None
        out.append(item)
    return out


@router.patch("/{notification_id}", response_model=NotificationOut)
def patch_notification(
    notification_id: str,
    payload: NotificationPatch,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")

    now = datetime.now(timezone.utc)
    if payload.action == "read":
        notif.status = "read"
        notif.read_at = now
    elif payload.action == "unread":
        notif.status = "unread"
        notif.read_at = None
    elif payload.action == "dismiss":
        notif.status = "dismissed"
        notif.dismissed_at = now
        notif.snoozed_until = None
        if notif.is_alarm:
            desktop_alarm.stop()
    elif payload.action == "snooze":
        mins = payload.snooze_minutes or 10
        notif.status = "snoozed"
        notif.snoozed_until = now + timedelta(minutes=mins)
        if notif.is_alarm:
            desktop_alarm.stop()

    db.commit()
    db.refresh(notif)
    dev_map = _device_name_map(db, user.id)
    out = NotificationOut.model_validate(notif)
    out.device_name = dev_map.get(notif.device_id) if notif.device_id else None
    return out


@router.delete("/{notification_id}", response_model=MessageResponse)
def delete_notification(
    notification_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.scalar(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user.id,
        )
    )
    if notif is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    db.delete(notif)
    db.commit()
    return MessageResponse(message="Notification deleted.")
