from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from app import macos_daemon
from app.models.device import Device
from app.models.notification import Notification, ScheduledReminder
from app.models.user import User
from app.services.notification_service import get_or_create_preferences
from tests.conftest import auth_headers, register_user


def test_network_info_requires_auth_and_returns_lan_urls(client):
    # Unauthenticated requests must be rejected
    unauth = client.get("/api/system/network-info")
    assert unauth.status_code == 401

    tok, _user = register_user(client, "phoneowner@example.com", "StrongPass123!")
    resp = client.get("/api/system/network-info", headers=auth_headers(tok))
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["api_url"].startswith("http://")
    assert data["api_url"].endswith(":8000")
    assert data["readings_endpoint"] == f"{data['api_url']}/api/battery/readings"
    assert data["web_url"].endswith(":5173")
    assert data["mdns_hostname"].endswith(".local")
    assert data["mdns_api_url"].endswith(":8000")


def test_ios_shortcuts_stringified_payload_ingests_and_triggers_alarm(client, db_session):
    tok, user = register_user(client, "iphoneuser@example.com", "StrongPass123!")
    create_resp = client.post(
        "/api/devices",
        headers=auth_headers(tok),
        json={"name": "Sabarish iPhone", "device_type": "smartphone", "target_percentage": 80},
    )
    assert create_resp.status_code == 201, create_resp.text
    device_id = create_resp.json()["device"]["id"]
    api_key = create_resp.json()["api_key"]

    # Add a percentage alarm specifically for this phone
    alarm_resp = client.post(
        "/api/notifications/reminders",
        headers=auth_headers(tok),
        json={"label": "Unplug iPhone at 80%", "target_percentage": 80, "device_id": device_id},
    )
    assert alarm_resp.status_code == 201, alarm_resp.text

    # Missing X-Device-Key must still fail
    no_key = client.post(
        "/api/battery/readings",
        json={"battery_percentage": "82", "is_charging": "Yes", "power_plugged": "Yes"},
    )
    assert no_key.status_code == 401

    # Apple Shortcuts commonly serializes booleans as "Yes"/"No" and numbers as strings
    ingest = client.post(
        "/api/battery/readings",
        headers={"X-Device-Key": api_key},
        json={
            "battery_percentage": "82",
            "is_charging": "Yes",
            "power_plugged": "Yes",
            "os_platform": "iOS (Shortcuts)",
            "agent_version": "ios-shortcuts-1.0",
        },
    )
    assert ingest.status_code == 201, ingest.text
    reading = ingest.json()["reading"]
    assert reading["battery_percentage"] == 82.0
    assert reading["is_charging"] is True
    assert reading["power_plugged"] is True
    assert reading["data_source"] == "live"

    # Confirm percentage alarm fired for the phone
    notifs = db_session.query(Notification).filter_by(user_id=user["id"], device_id=device_id).all()
    assert any(n.is_alarm and "80%" in n.title or "80%" in n.message for n in notifs)

    # Confirm another stringified unplug reading cleanly records discharging state
    unplug = client.post(
        "/api/battery/readings",
        headers={"X-Device-Key": api_key},
        json={
            "battery_percentage": "82",
            "is_charging": "No",
            "power_plugged": "No",
            "os_platform": "iOS (Shortcuts)",
        },
    )
    assert unplug.status_code == 201, unplug.text
    assert unplug.json()["reading"]["is_charging"] is False
    assert unplug.json()["reading"]["power_plugged"] is False


def test_macos_daemon_includes_only_real_remote_devices_in_other_devices(client, db_session, monkeypatch, tmp_path: Path):
    monkeypatch.setattr(macos_daemon, "STATE_DIR", tmp_path)
    monkeypatch.setattr(macos_daemon, "STATUS_FILE", tmp_path / "status.json")
    monkeypatch.setattr(macos_daemon, "CONTROL_FILE", tmp_path / "control.json")

    _tok, user = register_user(client, "multidev@example.com", "StrongPass123!")
    mac = Device(
        user_id=user["id"],
        name="My MacBook Air",
        device_type="laptop",
        target_percentage=80,
        is_demo=False,
        is_local_host=True,
        last_battery_percentage=76.0,
        last_is_charging=True,
        last_power_plugged=True,
    )
    phone = Device(
        user_id=user["id"],
        name="Pixel 9",
        device_type="smartphone",
        os_platform="Android (Termux)",
        target_percentage=85,
        is_demo=False,
        is_local_host=False,
        last_battery_percentage=64.0,
        last_is_charging=True,
        last_power_plugged=True,
        last_temperature_c=32.5,
        battery_condition="Good",
        last_seen_at=datetime.now(timezone.utc),
    )
    demo = Device(
        user_id=user["id"],
        name="Ignore Demo",
        device_type="smartphone",
        target_percentage=80,
        is_demo=True,
        is_local_host=False,
    )
    db_session.add_all([mac, phone, demo])
    db_session.commit()

    db_user = db_session.get(User, user["id"])
    prefs = get_or_create_preferences(db_session, user["id"])
    snap = macos_daemon.write_status_snapshot(db_session, db_user, mac, prefs)

    assert "other_devices" in snap
    assert len(snap["other_devices"]) == 1
    entry = snap["other_devices"][0]
    assert entry["name"] == "Pixel 9"
    assert entry["device_type"] == "smartphone"
    assert entry["battery_percentage"] == 64.0
    assert entry["temperature_c"] == 32.5
    assert entry["battery_condition"] == "Good"
    assert entry["target_percentage"] == 85
    assert entry["last_seen_at"] is not None
