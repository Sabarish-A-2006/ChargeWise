from __future__ import annotations

import logging
import re
import shutil
import uuid
from pathlib import Path
from typing import Optional

from fastapi import HTTPException, UploadFile, status

from app.core.config import get_settings
from app.models.user import UserPreference

logger = logging.getLogger(__name__)

# Extension -> canonical MIME type
ALLOWED_AUDIO_TYPES: dict[str, str] = {
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
    ".m4a": "audio/mp4",
    ".aac": "audio/aac",
    ".webm": "audio/webm",
    ".flac": "audio/flac",
}

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9._\- ()]+")


_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def ringtones_root() -> Path:
    settings = get_settings()
    base = Path(settings.UPLOADS_DIR)
    if not base.is_absolute():
        base = _BACKEND_ROOT / base
    root = base.resolve() / "ringtones"
    root.mkdir(parents=True, exist_ok=True)
    return root


def sanitize_display_filename(filename: Optional[str], fallback_ext: str) -> str:
    base = Path(filename or f"custom_alarm{fallback_ext}").name
    cleaned = _SAFE_NAME_RE.sub("_", base).strip()
    if not cleaned:
        cleaned = f"custom_alarm{fallback_ext}"
    if len(cleaned) > 120:
        stem = Path(cleaned).stem[:110]
        ext = Path(cleaned).suffix[:10] or fallback_ext
        cleaned = f"{stem}{ext}"
    return cleaned


def _looks_like_audio(header: bytes, ext: str) -> bool:
    """Verify common audio container/frame signatures to reject disguised non-audio uploads."""
    if len(header) < 4:
        return False
    if ext == ".mp3":
        if header.startswith(b"ID3"):
            return True
        # MPEG audio frame sync: 11 set bits (0xFF followed by 0xE0 mask)
        return header[0] == 0xFF and (header[1] & 0xE0) == 0xE0
    if ext == ".wav":
        return header.startswith(b"RIFF") and header[8:12] == b"WAVE"
    if ext == ".ogg":
        return header.startswith(b"OggS")
    if ext == ".m4a":
        return header[4:8] == b"ftyp"
    if ext == ".aac":
        if header[0] == 0xFF and (header[1] & 0xF0) == 0xF0:
            return True
        return header[4:8] == b"ftyp"
    if ext == ".webm":
        return header.startswith(b"\x1a\x45\xdf\xa3")
    if ext == ".flac":
        return header.startswith(b"fLaC")
    return False


def resolve_ringtone_path(storage_key: Optional[str]) -> Optional[Path]:
    if not storage_key:
        return None
    root = ringtones_root()
    candidate = (root / storage_key).resolve()
    try:
        candidate.relative_to(root)
    except ValueError:
        logger.warning("Blocked path traversal attempt for ringtone key: %s", storage_key)
        return None
    return candidate


def delete_ringtone_file(storage_key: Optional[str]) -> None:
    path = resolve_ringtone_path(storage_key)
    if path and path.exists():
        try:
            path.unlink()
        except OSError as exc:
            logger.warning("Failed deleting ringtone file %s: %s", path, exc)


def delete_user_ringtones_dir(user_id: str) -> None:
    root = ringtones_root()
    user_dir = (root / user_id).resolve()
    try:
        user_dir.relative_to(root)
    except ValueError:
        return
    if user_dir.exists():
        shutil.rmtree(user_dir, ignore_errors=True)


async def save_custom_ringtone(user_id: str, upload: UploadFile, prefs: UserPreference) -> None:
    settings = get_settings()
    max_bytes = settings.MAX_RINGTONE_BYTES

    raw_name = upload.filename or ""
    ext = Path(raw_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_TYPES:
        allowed_list = ", ".join(sorted(e.lstrip(".").upper() for e in ALLOWED_AUDIO_TYPES))
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported audio format '{ext or 'unknown'}'. Allowed formats: {allowed_list}.",
        )

    # Read up to max_bytes + 1 in chunks to enforce limit safely without trusting Content-Length
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(64 * 1024)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"Audio file exceeds the {max_bytes // (1024 * 1024)} MB limit.",
            )
        chunks.append(chunk)

    data = b"".join(chunks)
    if total < 64:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded file is empty or too small to be a valid audio ringtone.",
        )

    if not _looks_like_audio(data[:32], ext):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"File content does not match a valid {ext.lstrip('.').upper()} audio file.",
        )

    user_dir = (ringtones_root() / user_id).resolve()
    user_dir.relative_to(ringtones_root())
    user_dir.mkdir(parents=True, exist_ok=True)

    new_key = f"{user_id}/{uuid.uuid4().hex}{ext}"
    target_path = resolve_ringtone_path(new_key)
    if target_path is None:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Failed to store ringtone.")

    old_key = prefs.custom_alarm_storage_key
    target_path.write_bytes(data)

    # Remove previous file after new file is safely written
    if old_key and old_key != new_key:
        delete_ringtone_file(old_key)

    prefs.custom_alarm_filename = sanitize_display_filename(raw_name, ext)
    prefs.custom_alarm_storage_key = new_key
    prefs.custom_alarm_mime = ALLOWED_AUDIO_TYPES[ext]
    prefs.custom_alarm_size_bytes = total
    prefs.alarm_sound = "custom"
