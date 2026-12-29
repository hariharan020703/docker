from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.services.errors import NotFound
from app.websocket.manager import manager

router = APIRouter()

CLOSE_UNKNOWN_DOCTOR = 4404


@router.websocket("/ws/queue/{doctor_id}")
async def queue_socket(socket: WebSocket, doctor_id: int) -> None:
    await socket.accept()
    try:
        await manager.connect(doctor_id, socket)
        while True:
            if await socket.receive_text() == "ping":
                await socket.send_text('{"type":"pong"}')
    except NotFound:
        await socket.close(CLOSE_UNKNOWN_DOCTOR, "Doctor not found")
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        manager.disconnect(doctor_id, socket)
