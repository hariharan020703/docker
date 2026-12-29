import uuid

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Doctor, Token, TokenSource, TokenStatus
from app.services import clock
from app.services.errors import Conflict, NotFound


async def _lock_doctor(session: AsyncSession, doctor_id: int) -> None:
    locked = await session.scalar(select(Doctor.id).where(Doctor.id == doctor_id).with_for_update())
    if locked is None:
        raise NotFound("Doctor not found")


async def _lock_token(session: AsyncSession, public_id: uuid.UUID) -> Token:
    doctor_id = await session.scalar(select(Token.doctor_id).where(Token.public_id == public_id))
    if doctor_id is None:
        raise NotFound("Token not found")
    await _lock_doctor(session, doctor_id)
    return (await session.scalars(select(Token).where(Token.public_id == public_id))).one()


async def create_token(
    session: AsyncSession, doctor_id: int, patient_name: str, source: TokenSource = TokenSource.ONLINE
) -> Token:
    await _lock_doctor(session, doctor_id)
    service_date = clock.today()
    last = await session.scalar(
        select(func.max(Token.number)).where(Token.doctor_id == doctor_id, Token.service_date == service_date)
    )
    token = Token(
        doctor_id=doctor_id,
        service_date=service_date,
        number=(last or 0) + 1,
        patient_name=patient_name,
        source=source,
    )
    session.add(token)
    await session.commit()
    return token


async def call_next(session: AsyncSession, doctor_id: int) -> Token:
    await _lock_doctor(session, doctor_id)
    service_date = clock.today()

    await session.execute(
        update(Token)
        .where(
            Token.doctor_id == doctor_id,
            Token.status == TokenStatus.SERVING,
            Token.service_date < service_date,
        )
        .values(status=TokenStatus.DONE)
    )

    current = await session.scalar(
        select(Token.number).where(Token.doctor_id == doctor_id, Token.status == TokenStatus.SERVING)
    )
    if current is not None:
        raise Conflict(f"Token {current} is being served. Mark it done or skip it first.")

    token = await session.scalar(
        select(Token)
        .where(
            Token.doctor_id == doctor_id,
            Token.service_date == service_date,
            Token.status == TokenStatus.WAITING,
        )
        .order_by(Token.number)
        .limit(1)
    )
    if token is None:
        raise Conflict("No patients are waiting")
    token.status = TokenStatus.SERVING
    token.called_at = clock.now()
    await session.commit()
    return token


async def mark_done(session: AsyncSession, public_id: uuid.UUID) -> Token:
    token = await _lock_token(session, public_id)
    if token.status != TokenStatus.SERVING:
        raise Conflict(f"Token {token.number} is {token.status}, not being served")
    token.status = TokenStatus.DONE
    token.finished_at = clock.now()
    await session.commit()
    return token


async def skip(session: AsyncSession, public_id: uuid.UUID) -> Token:
    token = await _lock_token(session, public_id)
    if token.status not in (TokenStatus.WAITING, TokenStatus.SERVING):
        raise Conflict(f"Token {token.number} is already {token.status}")
    token.status = TokenStatus.SKIPPED
    token.called_at = None
    await session.commit()
    return token


async def recall(session: AsyncSession, public_id: uuid.UUID) -> Token:
    token = await _lock_token(session, public_id)
    if token.status != TokenStatus.SKIPPED:
        raise Conflict(f"Token {token.number} is {token.status}, not skipped")
    if token.service_date != clock.today():
        raise Conflict("Only today's tokens can be recalled")
    token.status = TokenStatus.WAITING
    await session.commit()
    return token


async def list_today(session: AsyncSession, doctor_id: int) -> list[Token]:
    if await session.get(Doctor, doctor_id) is None:
        raise NotFound("Doctor not found")
    result = await session.scalars(
        select(Token)
        .where(Token.doctor_id == doctor_id, Token.service_date == clock.today())
        .order_by(Token.number)
    )
    return list(result)
