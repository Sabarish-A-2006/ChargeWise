from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers, register_user


def test_percentage_alarm_triggers_once_per_session_and_rearms_on_unplug(client):
    tok, _ = register_user(client, "pct_alarm@example.com", "StrongPass123!")
    created = client.post(
        "/api/devices",
        headers=auth_headers(tok),
        json={"name": "MacBook Test", "device_type": "laptop", "target_percentage": 100},
    ).json()
    dev_id = created["device"]["id"]
    key = created["api_key"]

    # Create a percentage alarm WITHOUT hour, minute, or days_of_week
    alarm = client.post(
        "/api/notifications/reminders",
        headers=auth_headers(tok),
        json={"label": "Unplug at 85%", "target_percentage": 85, "device_id": dev_id},
    )
    assert alarm.status_code == 201, alarm.text
    alarm_id = alarm.json()["id"]

    base = datetime.now(timezone.utc) - timedelta(minutes=30)

    def push(offset_m: int, pct: float, charging: bool, plugged: bool):
        r = client.post(
            "/api/battery/readings",
            headers={"X-Device-Key": key},
            json={
                "battery_percentage": pct,
                "is_charging": charging,
                "power_plugged": plugged,
                "recorded_at": (base + timedelta(minutes=offset_m)).isoformat(),
            },
        )
        assert r.status_code == 201, r.text

    def pct_alarm_notifs():
        rows = client.get("/api/notifications", headers=auth_headers(tok)).json()
        return [n for n in rows if n["notification_type"] == "scheduled_reminder"]

    # 1. Above 85% while discharging -> should NOT fire
    push(0, 90.0, False, False)
    assert len(pct_alarm_notifs()) == 0

    # 2. Charging below 85% -> should NOT fire
    push(5, 82.0, True, True)
    assert len(pct_alarm_notifs()) == 0

    # 3. Crosses 85% while charging -> FIRES once as an alarm!
    push(10, 86.0, True, True)
    fired = pct_alarm_notifs()
    assert len(fired) == 1
    assert fired[0]["is_alarm"] is True
    assert "85%" in fired[0]["message"]

    # 4. Still charging at 88% -> must NOT spam duplicate alarm
    push(15, 88.0, True, True)
    assert len(pct_alarm_notifs()) == 1

    # 5. Unplug -> closes session & re-arms alarm
    push(20, 88.0, False, False)

    # 6. New charging session crosses 85% again -> FIRES again!
    push(24, 80.0, True, True)
    push(28, 86.0, True, True)
    assert len(pct_alarm_notifs()) == 2

    # 7. Cleanup delete works
    assert client.delete(f"/api/notifications/reminders/{alarm_id}", headers=auth_headers(tok)).status_code == 200
