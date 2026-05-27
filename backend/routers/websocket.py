import asyncio
import json
from datetime import date
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from typing import Dict, Set

router = APIRouter(tags=["websocket"])

# Active WebSocket connections grouped by caregiver_id and date
# Structure: {(caregiver_id, date_str): {websocket1, websocket2, ...}}
active_connections: Dict[tuple[int, str], Set[WebSocket]] = {}


class ConnectionManager:
    """Manages WebSocket connections for real-time slot updates."""

    async def connect(self, websocket: WebSocket, caregiver_id: int, date_str: str):
        await websocket.accept()
        key = (caregiver_id, date_str)
        if key not in active_connections:
            active_connections[key] = set()
        active_connections[key].add(websocket)

    def disconnect(self, websocket: WebSocket, caregiver_id: int, date_str: str):
        key = (caregiver_id, date_str)
        if key in active_connections:
            active_connections[key].discard(websocket)
            if not active_connections[key]:
                del active_connections[key]

    async def broadcast_slot_update(
        self,
        caregiver_id: int,
        date_str: str,
        event_type: str,
        start_time: str,
        end_time: str,
    ):
        """Broadcast slot update to all clients watching this caregiver/date."""
        key = (caregiver_id, date_str)
        if key not in active_connections:
            return

        message = json.dumps({
            "event": event_type,  # "slot_booked" or "slot_freed"
            "caregiver_id": caregiver_id,
            "date": date_str,
            "start_time": start_time,
            "end_time": end_time,
        })

        disconnected = set()
        for websocket in active_connections[key]:
            try:
                await websocket.send_text(message)
            except Exception:
                disconnected.add(websocket)

        # Clean up disconnected clients
        for ws in disconnected:
            active_connections[key].discard(ws)


manager = ConnectionManager()


@router.websocket("/slots/live")
async def websocket_slot_updates(
    websocket: WebSocket,
    caregiver_id: int = Query(...),
    date: str = Query(...),
):
    """
    WebSocket endpoint for real-time slot availability updates.

    Connect: ws://localhost:8000/slots/live?caregiver_id=1&date=2025-06-01

    Messages sent:
    - {"event": "slot_booked", "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:00:00", "end_time": "11:00:00"}
    - {"event": "slot_freed", "caregiver_id": 1, "date": "2025-06-01", "start_time": "10:00:00", "end_time": "11:00:00"}
    """
    await manager.connect(websocket, caregiver_id, date)

    try:
        # Send initial connection confirmation
        await websocket.send_text(json.dumps({
            "event": "connected",
            "caregiver_id": caregiver_id,
            "date": date,
            "message": "Listening for slot updates",
        }))

        # Keep connection alive and handle incoming messages
        while True:
            try:
                # Wait for ping/pong or disconnect
                data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)

                # Handle ping
                if data == "ping":
                    await websocket.send_text(json.dumps({"event": "pong"}))

            except asyncio.TimeoutError:
                # Send keepalive ping
                try:
                    await websocket.send_text(json.dumps({"event": "ping"}))
                except Exception:
                    break

    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(websocket, caregiver_id, date)


# Function to be called from booking_service when a slot is booked/freed
async def notify_slot_booked(caregiver_id: int, date_obj: date, start_time: str, end_time: str):
    """Notify all watchers that a slot was booked."""
    await manager.broadcast_slot_update(
        caregiver_id=caregiver_id,
        date_str=str(date_obj),
        event_type="slot_booked",
        start_time=start_time,
        end_time=end_time,
    )


async def notify_slot_freed(caregiver_id: int, date_obj: date, start_time: str, end_time: str):
    """Notify all watchers that a slot was freed (cancellation)."""
    await manager.broadcast_slot_update(
        caregiver_id=caregiver_id,
        date_str=str(date_obj),
        event_type="slot_freed",
        start_time=start_time,
        end_time=end_time,
    )
