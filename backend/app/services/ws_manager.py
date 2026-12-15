from __future__ import annotations

import asyncio
from typing import Any, Dict, List

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self.event_connections: List[WebSocket] = []
        self.trace_connections: List[WebSocket] = []
        self._loop: asyncio.AbstractEventLoop | None = None

    def set_loop(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop

    async def connect(self, websocket: WebSocket, channel: str = "events") -> None:
        await websocket.accept()
        if channel == "trace":
            self.trace_connections.append(websocket)
        else:
            self.event_connections.append(websocket)

    def disconnect(self, websocket: WebSocket, channel: str = "events") -> None:
        target = self.trace_connections if channel == "trace" else self.event_connections
        if websocket in target:
            target.remove(websocket)

    async def broadcast(self, channel: str, message: Dict[str, Any]) -> None:
        target = list(self.trace_connections if channel == "trace" else self.event_connections)
        stale: List[WebSocket] = []
        for ws in target:
            try:
                await ws.send_json(message)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.disconnect(ws, channel)

    def emit_sync(self, channel: str, message: Dict[str, Any]) -> None:
        if self._loop and self._loop.is_running():
            try:
                asyncio.run_coroutine_threadsafe(self.broadcast(channel, message), self._loop)
            except Exception:
                pass


ws_manager = ConnectionManager()
