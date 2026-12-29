import asyncio
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from app.models import Token, TokenStatus
from app.services import clock, queue


async def join(client, doctor_id=1, name="Asha"):
    response = await client.post("/api/tokens", json={"name": name, "doctor_id": doctor_id})
    assert response.status_code == 201, response.text
    return response.json()


async def test_three_doctors_are_seeded(client):
    assert len((await client.get("/api/doctors")).json()) == 3


async def test_numbers_are_sequential_per_doctor(client):
    assert [(await join(client, 1))["number"] for _ in range(3)] == [1, 2, 3]
    assert (await join(client, 2))["number"] == 1


async def test_numbers_reset_each_day(session_factory, monkeypatch):
    async def create():
        async with session_factory() as session:
            return (await queue.create_token(session, 1, "Asha")).number

    monkeypatch.setattr(clock, "today", lambda: date(2026, 1, 1))
    assert [await create(), await create()] == [1, 2]
    monkeypatch.setattr(clock, "today", lambda: date(2026, 1, 2))
    assert await create() == 1


def test_clinic_day_uses_kolkata_time(monkeypatch):
    class FakeDatetime(datetime):
        @classmethod
        def now(cls, tz=None):
            return datetime(2026, 1, 1, 19, 0, tzinfo=ZoneInfo("UTC")).astimezone(tz)

    monkeypatch.setattr(clock, "datetime", FakeDatetime)
    assert clock.today() == date(2026, 1, 2)


async def test_concurrent_joins_get_unique_gapless_numbers(client):
    tokens = await asyncio.gather(*(join(client) for _ in range(30)))
    assert sorted(t["number"] for t in tokens) == list(range(1, 31))


async def test_people_ahead_and_default_wait(client, staff):
    first, _, third = [await join(client) for _ in range(3)]
    assert (first["people_ahead"], first["estimated_wait_minutes"]) == (0, 0)
    assert (third["people_ahead"], third["estimated_wait_minutes"]) == (2, 16)

    await client.post("/api/staff/doctors/1/call-next", headers=staff)
    assert (await client.get(f"/api/tokens/{third['public_id']}")).json()["people_ahead"] == 2


async def test_wait_uses_only_the_last_ten_consultations(client, session_factory):
    base = clock.now() - timedelta(days=2)
    async with session_factory() as session:
        for i in range(12):
            called = base + timedelta(hours=2 * i)
            session.add(
                Token(
                    doctor_id=1,
                    service_date=base.date(),
                    number=i + 1,
                    patient_name="Old",
                    status=TokenStatus.DONE,
                    called_at=called,
                    finished_at=called + timedelta(minutes=60 if i < 2 else 5),
                )
            )
        await session.commit()
    await join(client)
    await join(client)
    assert (await join(client))["estimated_wait_minutes"] == 10


async def test_invalid_input(client):
    for body in ({"name": "   ", "doctor_id": 1}, {"name": "x" * 81, "doctor_id": 1}):
        assert (await client.post("/api/tokens", json=body)).status_code == 422
    assert (await client.post("/api/tokens", json={"name": "A", "doctor_id": 999})).status_code == 404
    assert (await client.get("/api/tokens/00000000-0000-4000-8000-000000000000")).status_code == 404
