from __future__ import annotations

from datetime import datetime, timedelta, timezone

from tests.conftest import auth_headers, register_user


def test_device_crud_isolation_and_qr_pairing(client):
    tok_a, _ = register_user(client, "alice@example.com", "AlicePass123!")
    tok_b, _ = register_user(client, "bob@example.com", "BobPass123!")

    created = client.post(
        "/api/devices",
        headers=auth_headers(tok_a),
        json={"name": "Alice MacBook", "device_type": "laptop", "target_percentage": 80},
    )
    assert created.status_code == 201
    dev_a_id = created.json()["device"]["id"]
    api_key = created.json()["api_key"]
    assert api_key.startswith("cw_")

    # Bob CANNOT view, update, delete, or read Alice's device
    assert client.get(f"/api/devices/{dev_a_id}", headers=auth_headers(tok_b)).status_code == 404
    assert client.patch(f"/api/devices/{dev_a_id}", headers=auth_headers(tok_b), json={"name": "Hacked"}).status_code == 404
    assert client.delete(f"/api/devices/{dev_a_id}", headers=auth_headers(tok_b)).status_code == 404
    assert client.get(f"/api/battery/{dev_a_id}/history", headers=auth_headers(tok_b)).status_code == 404
    assert client.get(f"/api/predictions/{dev_a_id}/latest", headers=auth_headers(tok_b)).status_code == 404

    # Alice rotates key -> old key stops working
    rot = client.post(f"/api/devices/{dev_a_id}/rotate-key", headers=auth_headers(tok_a))
    assert rot.status_code == 200
    new_key = rot.json()["api_key"]
    assert new_key != api_key

    old_push = client.post(
        "/api/battery/readings",
        headers={"X-Device-Key": api_key},
        json={"battery_percentage": 55, "is_charging": True, "power_plugged": True},
    )
    assert old_push.status_code == 401

    new_push = client.post(
        "/api/battery/readings",
        headers={"X-Device-Key": new_key},
        json={"battery_percentage": 55, "is_charging": True, "power_plugged": True},
    )
    assert new_push.status_code == 201
    assert new_push.json()["data_source"] == "live"

    # QR pairing flow
    pt_resp = client.post(
        "/api/devices/pairing-tokens",
        headers=auth_headers(tok_b),
        json={"suggested_name": "Bob ThinkPad", "suggested_type": "laptop"},
    )
    assert pt_resp.status_code == 201
    pt = pt_resp.json()["pairing_token"]

    claim = client.post(
        "/api/devices/pair",
        json={"pairing_token": pt, "os_platform": "Windows 11"},
    )
    assert claim.status_code == 201
    assert claim.json()["device"]["name"] == "Bob ThinkPad"

    # Cannot reuse claimed token
    assert client.post("/api/devices/pair", json={"pairing_token": pt}).status_code == 400


def test_real_device_blocks_missing_device_key(client):
    tok, _ = register_user(client, "honest@example.com", "HonestPass123!")
    dev = client.post("/api/devices", headers=auth_headers(tok), json={"name": "Real Laptop", "device_type": "laptop"}).json()["device"]

    spoof = client.post(
        "/api/battery/readings",
        headers=auth_headers(tok),
        json={"device_id": dev["id"], "battery_percentage": 90, "is_charging": True, "power_plugged": True},
    )
    assert spoof.status_code == 401


def test_charging_session_lifecycle_predictions_and_notifications(client, db_session):
    tok, _ = register_user(client, "live@example.com", "LivePass123!")
    created = client.post(
        "/api/devices",
        headers=auth_headers(tok),
        json={"name": "Workstation Laptop", "device_type": "laptop", "target_percentage": 80},
    ).json()
    dev_id = created["device"]["id"]
    key = created["api_key"]

    base = datetime.now(timezone.utc) - timedelta(minutes=25)
    readings = [
        (0, 50.0, True, True, 32.0),
        (5, 56.0, True, True, 33.0),
        (10, 62.0, True, True, 34.0),
        (15, 72.0, True, True, 34.5),  # within almost_complete threshold (10%)
        (20, 81.0, True, True, 35.0),  # hits target -> completion alarm!
        (24, 82.0, False, False, 34.0),  # unplugged -> closes session + disconnect alert
    ]

    for offset_m, pct, charging, plugged, temp in readings:
        resp = client.post(
            "/api/battery/readings",
            headers={"X-Device-Key": key},
            json={
                "battery_percentage": pct,
                "is_charging": charging,
                "power_plugged": plugged,
                "temperature_c": temp,
                "recorded_at": (base + timedelta(minutes=offset_m)).isoformat(),
            },
        )
        assert resp.status_code == 201, resp.text

    sessions = client.get("/api/charging-sessions", headers=auth_headers(tok)).json()
    assert sessions["total"] == 1
    assert sessions["items"][0]["status"] == "completed"
    assert sessions["items"][0]["start_percentage"] == 50.0
    assert sessions["items"][0]["end_percentage"] == 82.0

    notifs = client.get("/api/notifications", headers=auth_headers(tok)).json()
    types = {n["notification_type"] for n in notifs}
    assert "charging_almost_complete" in types
    assert "charging_complete" in types
    assert "battery_disconnected" in types

    # Snooze then dismiss flow
    alarm_id = next(n["id"] for n in notifs if n["notification_type"] == "charging_complete")
    snoozed = client.patch(f"/api/notifications/{alarm_id}", headers=auth_headers(tok), json={"action": "snooze", "snooze_minutes": 5})
    assert snoozed.status_code == 200
    assert snoozed.json()["status"] == "snoozed"

    dismissed = client.patch(f"/api/notifications/{alarm_id}", headers=auth_headers(tok), json={"action": "dismiss"})
    assert dismissed.status_code == 200
    assert dismissed.json()["status"] == "dismissed"

    # CSV export
    csv_resp = client.get("/api/charging-sessions/export", headers=auth_headers(tok))
    assert csv_resp.status_code == 200
    assert "Workstation Laptop" in csv_resp.text

    # Prediction & Analytics & Demo isolation
    pred = client.post(f"/api/predictions/{dev_id}", headers=auth_headers(tok))
    assert pred.status_code == 200
    assert pred.json()["prediction_state"] in ("reached_target", "stale", "disconnected")


def test_demo_endpoints_removed_and_model_info_honest(client):
    tok, _ = register_user(client, "nodemo@example.com", "DemoPass123!")
    assert client.post("/api/battery/demo/setup", headers=auth_headers(tok)).status_code in (404, 405)
    assert client.post("/api/battery/demo/tick", headers=auth_headers(tok)).status_code in (404, 405)

    info = client.get("/api/predictions/model/info")
    assert info.status_code == 200
    assert info.json()["is_synthetic_data"] is False
    assert info.json()["trained"] is False

    ask = client.post(
        "/api/assistant/ask",
        headers=auth_headers(tok),
        json={"question": "Show my battery health, cycles, and voltage"},
    )
    assert ask.status_code == 200
    assert ask.json()["contains_demo_data"] is False


def test_websocket_auth_and_ping_pong(client):
    tok, _ = register_user(client, "ws@example.com", "WebSockPass123!")
    with client.websocket_connect(f"/ws?token={tok}") as ws:
        msg = ws.receive_json()
        assert msg["type"] == "connected"
        ws.send_text("ping")
        pong = ws.receive_json()
        assert pong["type"] == "pong"


def test_scheduler_fires_snoozed_alarm_and_reminders(client, db_session):
    from datetime import datetime, timedelta, timezone
    from app.services.notification_service import run_scheduler_tick

    tok, _ = register_user(client, "sched@example.com", "SchedPass123!")
    alarm = client.post("/api/notifications/test-alarm", headers=auth_headers(tok), json={"title": "Test"}).json()
    client.patch(f"/api/notifications/{alarm['id']}", headers=auth_headers(tok), json={"action": "snooze", "snooze_minutes": 1})

    now_future = datetime.now(timezone.utc) + timedelta(minutes=2)
    stats = run_scheduler_tick(db_session, now=now_future)
    assert stats["snooze_fired"] == 1
