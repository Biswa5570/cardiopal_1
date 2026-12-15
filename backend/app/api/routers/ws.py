from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.ws_manager import ws_manager

router = APIRouter(tags=["websockets"])


@router.websocket("/ws/events")
async def ws_events(websocket: WebSocket):
    await ws_manager.connect(websocket, channel="events")
    try:
        await websocket.send_json({"type": "connected", "channel": "events", "simulation_only": True})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, channel="events")


@router.websocket("/ws/agent-trace")
async def ws_agent_trace(websocket: WebSocket):
    await ws_manager.connect(websocket, channel="trace")
    try:
        await websocket.send_json({"type": "connected", "channel": "trace", "simulation_only": True})
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket, channel="trace")
