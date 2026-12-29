from __future__ import annotations

import json
from pathlib import Path

from app import macos_daemon
from app.models.device import Device
from app.models.notification import Notification, ScheduledReminder
from app.services.notification_service import get_or_create_preferences
from tests.conftest import register_user


def test_macos_daemon_status_snapshot_and_control_commands(client, db_session, monkeypatch, tmp_path: Path):
    monkeypatch.setattr(macos_daemon, "STATE_DIR", tmp_path)
    monkeypatch.setattr(macos_daemon, "STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(macos_daemon, "CONTROL_FILE", tmp_path / "control.json")

    _tok, user = register_user(client, "macdaemon@example.com", "StrongPass123!")
    dev = Device(
        user_id=user["id"],
        name="Test MacBook Air",
        device_type="laptop",
        model_name="MacBookAir10,1",
        os_platform="macOS 27.2.1",
        target_percentage=80,
        is_demo=False,
        is_local_host=True,
        last_battery_percentage=91.0,
        last_is_charging=False,
        last_power_plugged=False,
        last_battery_health_pct=90.0,
        battery_condition="Normal",
        last_cycle_count=142,
    )
    db_session.add(dev)
    db_session.commit()

    from app.models.user import User

    db_user = db_session.get(User, user["id"])
    prefs = get_or_create_preferences(db_session, user["id"])
    snap = macos_daemon.write_status_snapshot(db_session, db_user, dev, prefs)
    assert snap["mode"] == "offline_native_macos"
    assert snap["battery_percentage"] == 91.0
    assert (tmp_path / "status.json").exists()

    # Control: set_target -> 85%
    (tmp_path / "control.json").write_text(json.dumps({"action": "set_target", "target_percentage": 85}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    db_session.refresh(dev)
    assert dev.target_percentage == 85

    # Control: add_alarm -> 82%
    (tmp_path / "control.json").write_text(json.dumps({"action": "add_alarm", "target_percentage": 82, "label": "Unplug"}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    alarms = db_session.query(ScheduledReminder).filter_by(user_id=user["id"]).all()
    assert len(alarms) == 1 and alarms[0].target_percentage == 82

    # Control: toggle_alarm_item
    (tmp_path / "control.json").write_text(json.dumps({"action": "toggle_alarm_item", "alarm_id": alarms[0].id}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    db_session.refresh(alarms[0])
    assert alarms[0].is_active is False

    # Control: delete_alarm
    (tmp_path / "control.json").write_text(json.dumps({"action": "delete_alarm", "alarm_id": alarms[0].id}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    assert db_session.query(ScheduledReminder).filter_by(user_id=user["id"]).count() == 0

    # Control: toggle_mute
    (tmp_path / "control.json").write_text(json.dumps({"action": "toggle_mute"}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    db_session.refresh(prefs)
    assert prefs.alarm_enabled is False

    # Control: dismiss_alarm
    notif = Notification(
        user_id=user["id"],
        device_id=dev.id,
        notification_type="charging_complete",
        severity="success",
        title="Target reached",
        message="Unplug",
        is_alarm=True,
        status="unread",
    )
    db_session.add(notif)
    db_session.commit()
    (tmp_path / "control.json").write_text(json.dumps({"action": "dismiss_alarm", "notification_id": notif.id}))
    assert macos_daemon.process_control_command(db_session, set()) is True
    db_session.refresh(notif)
    assert notif.status == "dismissed"
