import asyncio
from datetime import timedelta

import pytest
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError

from app.models import Token, TokenStatus
from app.services import clock
from tests.test_tokens import join

CALL_NEXT = "/api/staff/doctors/1/call-next"


async def act(client, staff, token, action):
    return await client.post(f"/api/staff/tokens/{token['public_id']}/{action}", headers=staff)


async def test_staff_endpoints_need_a_valid_jwt(client):
    bad = {"Authorization": "Bearer nonsense"}
    for headers in ({}, bad):
        assert (await client.post(CALL_NEXT, headers=headers)).status_code == 401
        assert (await client.get("/api/staff/doctors/1/tokens", headers=headers)).status_code == 401
    assert (await client.post("/api/staff/login", json={"password": "wrong"})).status_code == 401


async def test_concurrent_call_next_serves_exactly_one(client, staff, session_factory):
    for _ in range(5):
        await join(client)
    responses = await asyncio.gather(*(client.post(CALL_NEXT, headers=staff) for _ in range(20)))
    codes = [r.status_code for r in responses]
    assert codes.count(200) == 1
    assert codes.count(409) == 19
    assert next(r for r in responses if r.status_code == 200).json()["number"] == 1
    async with session_factory() as session:
        serving = await session.scalar(
            select(func.count()).select_from(Token).where(Token.status == TokenStatus.SERVING)
        )
    assert serving == 1


async def test_database_rejects_a_second_serving_token(session_factory):
    async with session_factory() as session:
        for number in (1, 2):
            session.add(
                Token(
                    doctor_id=1,
                    service_date=clock.today(),
                    number=number,
                    patient_name="x",
                    status=TokenStatus.SERVING,
                )
            )
        with pytest.raises(IntegrityError, match="uq_one_serving_per_doctor"):
            await session.commit()


async def test_doctors_are_independent(client, staff):
    await join(client, 1)
    await join(client, 2)
    assert (await client.post(CALL_NEXT, headers=staff)).status_code == 200
    assert (await client.post("/api/staff/doctors/2/call-next", headers=staff)).status_code == 200


async def test_full_status_flow(client, staff):
    first, second = await join(client), await join(client)

    assert (await act(client, staff, first, "done")).status_code == 409
    await client.post(CALL_NEXT, headers=staff)
    assert (await act(client, staff, first, "skip")).json()["status"] == "skipped"
    assert (await act(client, staff, first, "skip")).status_code == 409

    assert (await client.post(CALL_NEXT, headers=staff)).json()["number"] == 2
    assert (await act(client, staff, second, "recall")).status_code == 409
    assert (await act(client, staff, second, "done")).json()["status"] == "done"

    assert (await act(client, staff, first, "recall")).json()["status"] == "waiting"
    assert (await client.post(CALL_NEXT, headers=staff)).json()["number"] == 1


async def test_call_next_with_empty_queue(client, staff):
    assert (await client.post(CALL_NEXT, headers=staff)).status_code == 409


async def test_serving_token_from_yesterday_does_not_block_today(client, staff, session_factory):
    async with session_factory() as session:
        session.add(
            Token(
                doctor_id=1,
                service_date=clock.today() - timedelta(days=1),
                number=9,
                patient_name="Left open",
                status=TokenStatus.SERVING,
                called_at=clock.now() - timedelta(days=1),
            )
        )
        await session.commit()
    await join(client)
    assert (await client.post(CALL_NEXT, headers=staff)).json()["number"] == 1
    queue = (await client.get("/api/doctors/1/queue")).json()
    assert queue["average_consult_minutes"] == 8


async def test_walk_in_shares_the_number_sequence(client, staff):
    await join(client)
    response = await client.post("/api/staff/doctors/1/walk-ins", json={"name": "Ravi"}, headers=staff)
    assert response.status_code == 201
    assert (response.json()["number"], response.json()["source"]) == (2, "walk_in")
