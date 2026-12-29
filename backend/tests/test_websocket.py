import asyncio
import json

import pytest
from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed

from tests.test_tokens import join

CALL_NEXT = "/api/staff/doctors/1/call-next"


async def receive(ws):
    return json.loads(await asyncio.wait_for(ws.recv(), 5))


async def assert_silent(ws):
    with pytest.raises(TimeoutError):
        await asyncio.wait_for(ws.recv(), 0.3)


async def test_snapshot_on_connect_then_after_every_change(client, staff, base_url):
    token = await join(client, name="Secret Name")
    async with connect(f"ws://{base_url}/ws/queue/1") as a, connect(f"ws://{base_url}/ws/queue/1") as b:
        for ws in (a, b):
            first = await receive(ws)
            assert (first["now_serving"], first["next_tokens"]) == (None, [1])

        async def expect(serving, upcoming):
            for ws in (a, b):
                raw = await asyncio.wait_for(ws.recv(), 5)
                assert "Secret Name" not in raw and "public_id" not in raw
                message = json.loads(raw)
                assert (message["now_serving"], message["next_tokens"]) == (serving, upcoming)

        await join(client, name="Secret Name")
        await expect(None, [1, 2])
        await client.post(CALL_NEXT, headers=staff)
        await expect(1, [2])
        action = f"/api/staff/tokens/{token['public_id']}"
        await client.post(f"{action}/skip", headers=staff)
        await expect(None, [2])
        await client.post(f"{action}/recall", headers=staff)
        await expect(None, [1, 2])


async def test_only_viewers_of_that_doctor_are_notified(client, base_url):
    async with connect(f"ws://{base_url}/ws/queue/2") as ws:
        await receive(ws)
        await join(client, 1)
        await assert_silent(ws)


async def test_no_broadcast_when_nothing_was_committed(client, staff, base_url):
    async with connect(f"ws://{base_url}/ws/queue/1") as ws:
        await receive(ws)
        assert (await client.post(CALL_NEXT, headers=staff)).status_code == 409
        await assert_silent(ws)


async def test_last_message_after_a_burst_is_the_final_state(client, base_url):
    async with connect(f"ws://{base_url}/ws/queue/1") as ws:
        await receive(ws)
        await asyncio.gather(*(join(client) for _ in range(15)))
        counts = [(await receive(ws))["waiting_count"] for _ in range(15)]
    assert counts == sorted(counts), "an older snapshot arrived after a newer one"
    assert counts[-1] == 15


async def test_ping_pong_and_unknown_doctor(base_url):
    async with connect(f"ws://{base_url}/ws/queue/1") as ws:
        await receive(ws)
        await ws.send("ping")
        assert await receive(ws) == {"type": "pong"}
    async with connect(f"ws://{base_url}/ws/queue/999") as ws:
        with pytest.raises(ConnectionClosed):
            await ws.recv()
        assert ws.close_code == 4404
