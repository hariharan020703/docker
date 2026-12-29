import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import Doctor
from app.schemas import DoctorOut, QueueSnapshot, TokenCreate, TokenStatusOut
from app.services import queue, snapshot
from app.websocket.manager import manager

router = APIRouter(prefix="/api", tags=["public"])
Session = Annotated[AsyncSession, Depends(get_session)]


@router.get("/doctors", response_model=list[DoctorOut])
async def list_doctors(session: Session):
    return (await session.scalars(select(Doctor).order_by(Doctor.id))).all()


@router.get("/doctors/{doctor_id}/queue")
async def get_queue(doctor_id: int, session: Session) -> QueueSnapshot:
    return await snapshot.build_snapshot(session, doctor_id)


@router.post("/tokens", status_code=201)
async def join_queue(body: TokenCreate, session: Session, background: BackgroundTasks) -> TokenStatusOut:
    token = await queue.create_token(session, body.doctor_id, body.name)
    background.add_task(manager.broadcast, token.doctor_id)
    return await snapshot.build_token_status(session, token.public_id)


@router.get("/tokens/{public_id}")
async def get_token(public_id: uuid.UUID, session: Session) -> TokenStatusOut:
    return await snapshot.build_token_status(session, public_id)
