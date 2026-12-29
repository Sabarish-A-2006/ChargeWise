from __future__ import annotations

import io
import struct
from pathlib import Path

from tests.conftest import auth_headers, register_user


def _make_minimal_wav(duration_bytes: int = 128) -> bytes:
    """Create a valid minimal PCM WAV header + silence bytes."""
    data = b"\x00" * duration_bytes
    header = (
        b"RIFF"
        + struct.pack("<I", 36 + len(data))
        + b"WAVEfmt "
        + struct.pack("<IHHIIHH", 16, 1, 1, 8000, 8000, 1, 8)
        + b"data"
        + struct.pack("<I", len(data))
    )
    return header + data


def test_custom_ringtone_upload_validate_stream_isolate_and_delete(client, monkeypatch, tmp_path: Path):
    from app.core.config import get_settings

    settings = get_settings()
    monkeypatch.setattr(settings, "UPLOADS_DIR", str(tmp_path / "uploads"))

    tok_a, user_a = register_user(client, "ring_a@example.com", "StrongPass123!")
    tok_b, _ = register_user(client, "ring_b@example.com", "StrongPass123!")

    # Selecting custom before uploading fails with 400
    pre = client.patch("/api/auth/preferences", headers=auth_headers(tok_a), json={"alarm_sound": "custom"})
    assert pre.status_code == 400

    # Unsupported extension rejected
    bad_ext = client.post(
        "/api/notifications/ringtone",
        headers=auth_headers(tok_a),
        files={"file": ("evil.exe", io.BytesIO(b"MZ" + b"\x00" * 100), "application/octet-stream")},
    )
    assert bad_ext.status_code == 400

    # Disguised non-audio file with .wav extension rejected via magic-byte check
    fake_wav = client.post(
        "/api/notifications/ringtone",
        headers=auth_headers(tok_a),
        files={"file": ("fake.wav", io.BytesIO(b"not a wav file at all!" * 10), "audio/wav")},
    )
    assert fake_wav.status_code == 400

    # Valid WAV upload succeeds and selects custom alarm_sound
    wav_bytes = _make_minimal_wav(256)
    ok = client.post(
        "/api/notifications/ringtone",
        headers=auth_headers(tok_a),
        files={"file": ("My Alarm!.wav", io.BytesIO(wav_bytes), "audio/wav")},
    )
    assert ok.status_code == 200, ok.text
    prefs = ok.json()
    assert prefs["alarm_sound"] == "custom"
    assert prefs["custom_alarm_filename"] == "My Alarm_.wav"
    assert prefs["custom_alarm_size_bytes"] == len(wav_bytes)

    # User A can stream the uploaded audio
    dl_a = client.get("/api/notifications/ringtone", headers=auth_headers(tok_a))
    assert dl_a.status_code == 200
    assert dl_a.content == wav_bytes
    assert dl_a.headers["content-type"].startswith("audio/wav")

    # User B cannot access User A's ringtone
    dl_b = client.get("/api/notifications/ringtone", headers=auth_headers(tok_b))
    assert dl_b.status_code == 404

    # Replace with a second WAV and confirm previous file is deleted
    user_dir = tmp_path / "uploads" / "ringtones" / user_a["id"]
    assert len(list(user_dir.iterdir())) == 1
    first_file = next(user_dir.iterdir())

    wav_bytes_2 = _make_minimal_wav(512)
    rep = client.post(
        "/api/notifications/ringtone",
        headers=auth_headers(tok_a),
        files={"file": ("Second.wav", io.BytesIO(wav_bytes_2), "audio/wav")},
    )
    assert rep.status_code == 200
    assert rep.json()["custom_alarm_filename"] == "Second.wav"
    assert not first_file.exists()
    assert len(list(user_dir.iterdir())) == 1

    # Deleting ringtone clears metadata, removes file, and reverts to pulse_chime
    rem = client.delete("/api/notifications/ringtone", headers=auth_headers(tok_a))
    assert rem.status_code == 200
    assert rem.json()["alarm_sound"] == "pulse_chime"
    assert rem.json()["custom_alarm_filename"] is None
    assert list(user_dir.iterdir()) == []

    # Account deletion also removes the user's ringtone directory
    reup = client.post(
        "/api/notifications/ringtone",
        headers=auth_headers(tok_a),
        files={"file": ("Final.wav", io.BytesIO(wav_bytes), "audio/wav")},
    )
    assert reup.status_code == 200
    assert user_dir.exists()
    deleted = client.delete("/api/auth/account", headers=auth_headers(tok_a))
    assert deleted.status_code == 200
    assert not user_dir.exists()
