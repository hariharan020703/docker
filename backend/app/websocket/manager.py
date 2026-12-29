import asyncio
import logging
from collections import defaultdict

from fastapi import WebSocket

from app.db import SessionLocal
from app.services.snapshot import build_snapshot

logger = logging.getLogger("queuelive.ws")

SEND_TIMEOUT_SECONDS = 3


class ConnectionManager:
    def __init__(self) -> None:
        self._sockets: dict[int, set[WebSocket]] = defaultdict(set)
        self._locks: dict[int, asyncio.Lock] = defaultdict(asyncio.Lock)

    async def connect(self, doctor_id: int, socket: WebSocket) -> None:
        async with self._locks[doctor_id]:
            payload = await self._load(doctor_id)
            await socket.send_text(payload)
            self._sockets[doctor_id].add(socket)

    def disconnect(self, doctor_id: int, socket: WebSocket) -> None:
        self._sockets[doctor_id].discard(socket)

    async def broadcast(self, doctor_id: int) -> None:
        try:
            async with self._locks[doctor_id]:
                sockets = list(self._sockets[doctor_id])
                if not sockets:
                    return
                payload = await self._load(doctor_id)
                await asyncio.gather(*(self._send(doctor_id, s, payload) for s in sockets))
        except Exception:
            logger.exception("Broadcast failed for doctor %s", doctor_id)

    async def broadcast_all(self) -> None:
        for doctor_id in list(self._sockets):
            await self.broadcast(doctor_id)

    async def _load(self, doctor_id: int) -> str:
        async with SessionLocal() as session:
            return (await build_snapshot(session, doctor_id)).model_dump_json()

    async def _send(self, doctor_id: int, socket: WebSocket, payload: str) -> None:
        try:
            await asyncio.wait_for(socket.send_text(payload), SEND_TIMEOUT_SECONDS)
        except Exception:
            self.disconnect(doctor_id, socket)
            try:
                await asyncio.wait_for(socket.close(), 1)
            except Exception:
                pass


manager = ConnectionManager()
