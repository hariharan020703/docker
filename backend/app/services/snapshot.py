import math
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Doctor, Token, TokenStatus
from app.schemas import DoctorOut, QueueSnapshot, TokenStatusOut
from app.services import clock
from app.services.errors import NotFound

NEXT_TOKENS = 5


async def average_consult_minutes(session: AsyncSession, doctor_id: int) -> float:
    settings = get_settings()
    recent = (
        select((Token.finished_at - Token.called_at).label("duration"))
        .where(
            Token.doctor_id == doctor_id,
            Token.status == TokenStatus.DONE,
            Token.called_at.is_not(None),
            Token.finished_at.is_not(None),
        )
        .order_by(Token.finished_at.desc())
        .limit(settings.consult_sample_size)
        .subquery()
    )
    average = await session.scalar(select(func.avg(recent.c.duration)))
    return settings.default_consult_minutes if average is None else average.total_seconds() / 60


async def build_snapshot(session: AsyncSession, doctor_id: int) -> QueueSnapshot:
    doctor = await session.get(Doctor, doctor_id)
    if doctor is None:
        raise NotFound("Doctor not found")
    service_date = clock.today()
    rows = (
        await session.execute(
            select(Token.number, Token.status)
            .where(
                Token.doctor_id == doctor_id,
                Token.service_date == service_date,
                Token.status.in_([TokenStatus.WAITING, TokenStatus.SERVING]),
            )
            .order_by(Token.number)
        )
    ).all()
    waiting = [number for number, status in rows if status == TokenStatus.WAITING]
    serving = [number for number, status in rows if status == TokenStatus.SERVING]
    return QueueSnapshot(
        doctor=DoctorOut.model_validate(doctor),
        service_date=service_date,
        now_serving=serving[0] if serving else None,
        next_tokens=waiting[:NEXT_TOKENS],
        waiting_count=len(waiting),
        average_consult_minutes=round(await average_consult_minutes(session, doctor_id), 1),
    )


async def build_token_status(session: AsyncSession, public_id: uuid.UUID) -> TokenStatusOut:
    row = (
        await session.execute(
            select(Token, Doctor).join(Doctor, Doctor.id == Token.doctor_id).where(Token.public_id == public_id)
        )
    ).one_or_none()
    if row is None:
        raise NotFound("Token not found")
    token, doctor = row

    is_today = token.service_date == clock.today()
    ahead = 0
    wait = 0
    if is_today and token.status == TokenStatus.WAITING:
        ahead = await session.scalar(
            select(func.count())
            .select_from(Token)
            .where(
                Token.doctor_id == token.doctor_id,
                Token.service_date == token.service_date,
                (Token.status == TokenStatus.SERVING)
                | ((Token.status == TokenStatus.WAITING) & (Token.number < token.number)),
            )
        )
        wait = math.ceil(ahead * await average_consult_minutes(session, token.doctor_id))
    return TokenStatusOut(
        public_id=token.public_id,
        number=token.number,
        status=token.status,
        service_date=token.service_date,
        is_today=is_today,
        doctor=DoctorOut.model_validate(doctor),
        people_ahead=ahead,
        estimated_wait_minutes=wait,
    )
