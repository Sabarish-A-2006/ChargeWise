from __future__ import annotations

import logging
import platform
from collections import deque
from typing import Any, Deque, Dict, Optional

import httpx

from chargewise_agent.config import AgentConfig

logger = logging.getLogger("chargewise_agent.client")


class ChargeWiseClient:
    def __init__(self, config: AgentConfig) -> None:
        self.config = config
        self._queue: Deque[Dict[str, Any]] = deque(maxlen=config.max_offline_queue)
        self._client = httpx.Client(
            base_url=config.api_url,
            timeout=10.0,
            verify=config.verify_tls,
        )

    def close(self) -> None:
        self._client.close()

    def _headers(self) -> Dict[str, str]:
        return {
            "X-Device-Key": self.config.device_key,
            "Content-Type": "application/json",
        }

    def send_reading(self, payload: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Send reading plus flush any buffered offline readings. Raises on transport failure."""
        self.flush_queue()
        resp = self._client.post("/api/battery/readings", json=payload, headers=self._headers())
        resp.raise_for_status()
        return resp.json()

    def enqueue(self, payload: Dict[str, Any]) -> None:
        self._queue.append(payload)

    def flush_queue(self) -> int:
        flushed = 0
        while self._queue:
            item = self._queue[0]
            try:
                resp = self._client.post("/api/battery/readings", json=item, headers=self._headers())
                resp.raise_for_status()
                self._queue.popleft()
                flushed += 1
            except httpx.HTTPError:
                break
        if flushed:
            logger.info("Reconnected and flushed %d buffered reading(s).", flushed)
        return flushed

    @property
    def buffered_count(self) -> int:
        return len(self._queue)


def claim_pairing_token(
    api_url: str,
    pairing_token: str,
    name: Optional[str] = None,
    device_type: str = "laptop",
) -> Dict[str, Any]:
    with httpx.Client(base_url=api_url.rstrip("/"), timeout=10.0) as client:
        resp = client.post(
            "/api/devices/pair",
            json={
                "pairing_token": pairing_token,
                "name": name or platform.node() or "Desktop Device",
                "device_type": device_type,
                "os_platform": f"{platform.system()} {platform.release()}",
            },
        )
        resp.raise_for_status()
        return resp.json()
