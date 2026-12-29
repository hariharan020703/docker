import uuid
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.models import TokenSource
from app.schemas import LoginIn, LoginOut, StaffTokenOut, WalkInCreate
from app.security import create_access_token, require_staff, verify_password
from app.services import queue
from app.websocket.manager import manager

auth_router = APIRouter(prefix="/api/staff", tags=["staff"])
router = APIRouter(prefix="/api/staff", tags=["staff"], dependencies=[Depends(require_staff)])
Session = Annotated[AsyncSession, Depends(get_session)]


@auth_router.post("/login")
async def login(body: LoginIn) -> LoginOut:
    if not verify_password(body.password):
        raise HTTPException(401, "Incorrect password")
    return LoginOut(access_token=create_access_token())


@router.get("/doctors/{doctor_id}/tokens", response_model=list[StaffTokenOut])
async def list_tokens(doctor_id: int, session: Session):
    return await queue.list_today(session, doctor_id)


@router.post("/doctors/{doctor_id}/call-next", response_model=StaffTokenOut)
async def call_next(doctor_id: int, session: Session, background: BackgroundTasks):
    token = await queue.call_next(session, doctor_id)
    background.add_task(manager.broadcast, doctor_id)
    return token


@router.post("/doctors/{doctor_id}/walk-ins", response_model=StaffTokenOut, status_code=201)
async def add_walk_in(doctor_id: int, body: WalkInCreate, session: Session, background: BackgroundTasks):
    token = await queue.create_token(session, doctor_id, body.name, TokenSource.WALK_IN)
    background.add_task(manager.broadcast, doctor_id)
    return token


@router.post("/tokens/{public_id}/done", response_model=StaffTokenOut)
async def mark_done(public_id: uuid.UUID, session: Session, background: BackgroundTasks):
    token = await queue.mark_done(session, public_id)
    background.add_task(manager.broadcast, token.doctor_id)
    return token


@router.post("/tokens/{public_id}/skip", response_model=StaffTokenOut)
async def skip(public_id: uuid.UUID, session: Session, background: BackgroundTasks):
    token = await queue.skip(session, public_id)
    background.add_task(manager.broadcast, token.doctor_id)
    return token


@router.post("/tokens/{public_id}/recall", response_model=StaffTokenOut)
async def recall(public_id: uuid.UUID, session: Session, background: BackgroundTasks):
    token = await queue.recall(session, public_id)
    background.add_task(manager.broadcast, token.doctor_id)
    return token
