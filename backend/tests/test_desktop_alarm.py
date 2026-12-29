from __future__ import annotations

from pathlib import Path
from unittest.mock import MagicMock, patch

from app.services.desktop_alarm_service import DesktopAlarmController
from tests.conftest import auth_headers, register_user


def test_desktop_alarm_capabilities_and_macos_command_resolution(monkeypatch, tmp_path: Path):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ENABLE_DESKTOP_AUDIO", True)

    ctrl = DesktopAlarmController()
    with patch("app.services.desktop_alarm_service.platform.system", return_value="Darwin"), patch(
        "app.services.desktop_alarm_service.shutil.which",
        side_effect=lambda name: f"/usr/bin/{name}" if name in ("afplay", "osascript") else None,
    ):
        caps = ctrl.capabilities()
        assert caps["available"] is True
        assert caps["platform"] == "macOS"
        assert caps["player"] == "afplay"
        assert caps["notifier"] == "osascript"
        assert "MP3" in caps["native_formats"]

        # Custom MP3 resolves directly to afplay -v <vol> <path>
        mp3 = tmp_path / "tone.mp3"
        mp3.write_bytes(b"ID3" + b"\x00" * 100)
        cmd, note = ctrl._resolve_audio_command("custom", 0.65, mp3)
        assert cmd == ["/usr/bin/afplay", "-v", "0.65", str(mp3)]
        assert note is None

        # Unsupported OGG falls back cleanly to built-in chime with explanation
        ogg = tmp_path / "tone.ogg"
        ogg.write_bytes(b"OggS" + b"\x00" * 100)
        cmd_ogg, note_ogg = ctrl._resolve_audio_command("custom", 0.8, ogg)
        assert cmd_ogg is not None and cmd_ogg[0] == "/usr/bin/afplay"
        assert note_ogg is not None and ".OGG" in note_ogg


def test_desktop_alarm_safe_osascript_uses_argv(monkeypatch):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "ENABLE_DESKTOP_AUDIO", True)

    ctrl = DesktopAlarmController()
    mock_run = MagicMock(return_value=MagicMock(returncode=0))
    with patch("app.services.desktop_alarm_service.platform.system", return_value="Darwin"), patch(
        "app.services.desktop_alarm_service.shutil.which",
        return_value="/usr/bin/osascript",
    ), patch("app.services.desktop_alarm_service.subprocess.run", mock_run):
        res = ctrl.send_native_notification('Battery "80%" Ready', "Unplug 'now'!")
        assert res["sent"] is True
        args = mock_run.call_args[0][0]
        assert args[0] == "osascript"
        assert args[-2] == 'Battery "80%" Ready'
        assert args[-1] == "Unplug 'now'!"


def test_desktop_alarm_preference_and_stop_endpoint(client):
    tok, _ = register_user(client, "desk_alarm@example.com", "StrongPass123!")

    # Toggle preference off and back on
    p_off = client.patch(
        "/api/auth/preferences",
        headers=auth_headers(tok),
        json={"desktop_alarm_enabled": False},
    )
    assert p_off.status_code == 200
    assert p_off.json()["desktop_alarm_enabled"] is False

    p_on = client.patch(
        "/api/auth/preferences",
        headers=auth_headers(tok),
        json={"desktop_alarm_enabled": True},
    )
    assert p_on.status_code == 200
    assert p_on.json()["desktop_alarm_enabled"] is True

    # Stop endpoint responds cleanly even when nothing is ringing
    stop = client.post("/api/notifications/stop-desktop-alarm", headers=auth_headers(tok))
    assert stop.status_code == 200
    assert "alarm" in stop.json()["message"].lower()

    # Push config exposes desktop alarm capability fields
    cfg = client.get("/api/notifications/push-config")
    assert cfg.status_code == 200
    body = cfg.json()
    assert "desktop_alarm_available" in body
    assert "desktop_alarm_formats" in body
