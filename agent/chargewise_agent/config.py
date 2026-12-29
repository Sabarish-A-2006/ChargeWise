from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class AgentConfig:
    api_url: str
    device_key: str
    polling_interval_seconds: int = 30
    max_backoff_seconds: int = 300
    max_offline_queue: int = 100
    verify_tls: bool = True


def load_config(
    config_path: Optional[str] = None,
    api_url_override: Optional[str] = None,
    device_key_override: Optional[str] = None,
    interval_override: Optional[int] = None,
) -> AgentConfig:
    file_data: dict = {}
    candidate = Path(config_path) if config_path else Path("config.json")
    if candidate.exists():
        file_data = json.loads(candidate.read_text(encoding="utf-8"))

    api_url = (
        api_url_override
        or os.environ.get("CHARGEWISE_API_URL")
        or file_data.get("api_url")
        or "http://localhost:8000"
    ).rstrip("/")

    device_key = (
        device_key_override
        or os.environ.get("CHARGEWISE_DEVICE_KEY")
        or file_data.get("device_key")
        or ""
    ).strip()

    interval = int(
        interval_override
        or os.environ.get("CHARGEWISE_POLL_INTERVAL")
        or file_data.get("polling_interval_seconds")
        or 30
    )
    interval = max(5, min(600, interval))

    return AgentConfig(
        api_url=api_url,
        device_key=device_key,
        polling_interval_seconds=interval,
        max_backoff_seconds=int(file_data.get("max_backoff_seconds", 300)),
        max_offline_queue=int(file_data.get("max_offline_queue", 100)),
        verify_tls=bool(file_data.get("verify_tls", True)),
    )


def save_config(path: str, api_url: str, device_key: str, polling_interval_seconds: int = 30) -> None:
    target = Path(path)
    target.write_text(
        json.dumps(
            {
                "api_url": api_url.rstrip("/"),
                "device_key": device_key,
                "polling_interval_seconds": polling_interval_seconds,
                "max_backoff_seconds": 300,
                "max_offline_queue": 100,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
