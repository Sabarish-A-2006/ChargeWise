from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from typing import Any, Dict, Set

from fastapi import WebSocket

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Thread-safe per-user WebSocket connection registry."""

    def __init__(self) -> None:
        self._connections: Dict[str, Set[WebSocket]] = defaultdict(set)
        self._lock = asyncio.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_event_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, user_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[user_id].add(websocket)
        logger.debug("WS connected for user=%s (active=%d)", user_id, len(self._connections[user_id]))

    async def disconnect(self, user_id: str, websocket: WebSocket) -> None:
        async with self._lock:
            sockets = self._connections.get(user_id)
            if sockets and websocket in sockets:
                sockets.remove(websocket)
            if sockets is not None and len(sockets) == 0:
                self._connections.pop(user_id, None)

    async def send_to_user(self, user_id: str, payload: Dict[str, Any]) -> None:
        async with self._lock:
            targets = list(self._connections.get(user_id, set()))
        if not targets:
            return
        dead: list[WebSocket] = []
        for ws in targets:
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        if dead:
            async with self._lock:
                for ws in dead:
                    self._connections.get(user_id, set()).discard(ws)

    def broadcast_from_thread(self, user_id: str, payload: Dict[str, Any]) -> None:
        """Schedule a JSON push from a synchronous endpoint or thread."""
        loop = self._loop
        if loop is None or loop.is_closed():
            return
        try:
            running = asyncio.get_running_loop()
            if running is loop:
                loop.create_task(self.send_to_user(user_id, payload))
                return
        except RuntimeError:
            pass
        try:
            asyncio.run_coroutine_threadsafe(self.send_to_user(user_id, payload), loop)
        except Exception as exc:
            logger.debug("Skipped WS broadcast: %s", exc)


ws_manager = ConnectionManager()
