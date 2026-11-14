"""Quick Match pairing, room handoff, and safety reports."""

import asyncio
import json
import uuid

import httpx
import pytest
import websockets
import websockets.exceptions

# websockets 12 raises InvalidStatusCode from the legacy client; newer releases
# raise InvalidStatus. Accept either so CI and local versions agree.
WS_REJECTED = tuple(
    exc
    for exc in (
        getattr(websockets.exceptions, "InvalidStatus", None),
        getattr(websockets.exceptions, "InvalidStatusCode", None),
    )
    if exc is not None
)


def _rejection_status(exc) -> int:
    return getattr(exc, "status_code", None) or exc.response.status_code
from sqlalchemy import select

from app.config import settings
from app.database import async_session
from app.models import Report


async def _recv_until(ws, msg_type: str, timeout: float = 8.0) -> dict:
    async def _inner():
        while True:
            data = json.loads(await ws.recv())
            if data.get("type") == msg_type:
                return data

    return await asyncio.wait_for(_inner(), timeout)


async def _connect_match(stack, origin=None):
    return await websockets.connect(f"{stack['ws_url']}/ws/match", origin=origin)


async def _matched_pair(stack):
    a = await _connect_match(stack)
    await _recv_until(a, "queued")

    b = await _connect_match(stack)
    first = await _recv_until(a, "matched")
    second = await _recv_until(b, "matched")
    await a.close()
    await b.close()

    assert first["room_id"] == second["room_id"]
    return first, second


class TestPairing:
    async def test_two_strangers_get_matched_room_and_tokens(self, stack):
        first, second = await _matched_pair(stack)

        assert first["type"] == "matched"
        assert first["room_id"] == first["match_id"]
        assert first["token"] != second["token"]
        assert first["report_token"] != second["report_token"]
        assert {first["role"], second["role"]} == {"host", "guest"}
        assert first["session_secret"] == second["session_secret"]
        assert len(first["session_secret"]) >= 40
        assert first["safety"]["report_available"] is True
        assert first["safety"]["max_participants"] == 2

    async def test_match_room_accepts_both_tokens_and_relays(self, stack):
        first, second = await _matched_pair(stack)
        room_id = first["room_id"]

        ws_a = await websockets.connect(
            f"{stack['ws_url']}/ws/chat?room_id={room_id}&token={first['token']}"
        )
        ws_b = await websockets.connect(
            f"{stack['ws_url']}/ws/chat?room_id={room_id}&token={second['token']}"
        )
        try:
            connected_a = await _recv_until(ws_a, "connected")
            assert connected_a["max_participants"] == 2
            await _recv_until(ws_b, "connected")

            async def two_peers():
                while True:
                    data = json.loads(await ws_a.recv())
                    if data.get("type") == "peer_list" and len(data.get("peers", [])) == 2:
                        return data

            roster = await asyncio.wait_for(two_peers(), 8)
            assert roster["peers"][0]["peer_id"].startswith("p_")

            await ws_a.send(json.dumps({"type": "signal", "encrypted_payload": "opaque"}))
            relayed = await _recv_until(ws_b, "signal")
            assert relayed["encrypted_payload"] == "opaque"
        finally:
            await ws_a.close()
            await ws_b.close()

    async def test_tokens_are_single_use(self, stack):
        first, _ = await _matched_pair(stack)
        room_id = first["room_id"]
        ws = await websockets.connect(
            f"{stack['ws_url']}/ws/chat?room_id={room_id}&token={first['token']}"
        )
        await _recv_until(ws, "connected")
        await ws.close()

        with pytest.raises(WS_REJECTED) as exc:
            await websockets.connect(
                f"{stack['ws_url']}/ws/chat?room_id={room_id}&token={first['token']}"
            )
        assert _rejection_status(exc.value) == 403

    async def test_leaving_queue_does_not_pair_dead_socket(self, stack):
        a = await _connect_match(stack)
        await _recv_until(a, "queued")
        await a.close()

        b = await _connect_match(stack)
        try:
            queued = await _recv_until(b, "queued")
            assert queued["type"] == "queued"
        finally:
            await b.close()

    async def test_queue_times_out(self, stack, monkeypatch):
        monkeypatch.setattr(settings, "MATCH_QUEUE_TIMEOUT_SECONDS", 0.3)
        a = await _connect_match(stack)
        try:
            await _recv_until(a, "queued")
            timed_out = await _recv_until(a, "timeout", timeout=5)
            assert timed_out["type"] == "timeout"
        finally:
            await a.close()

    async def test_rejects_disallowed_origin(self, stack):
        with pytest.raises(WS_REJECTED) as exc:
            await _connect_match(stack, origin="http://evil.example")
        assert _rejection_status(exc.value) == 403


class TestReports:
    async def test_report_accepts_once(self, stack):
        first, second = await _matched_pair(stack)

        async with httpx.AsyncClient(base_url=stack["base_url"], timeout=10) as client:
            r = await client.post(
                "/api/v1/report",
                json={"report_token": first["report_token"], "reason": "harassment"},
            )
            assert r.status_code == 202, r.text
            report_id = r.json()["report_id"]

            again = await client.post(
                "/api/v1/report",
                json={"report_token": first["report_token"], "reason": "spam"},
            )
            assert again.status_code == 403

            forged = await client.post(
                "/api/v1/report",
                json={"report_token": "not-a-real-token-xxxxxxxx", "reason": "spam"},
            )
            assert forged.status_code == 403

            bad_reason = await client.post(
                "/api/v1/report",
                json={"report_token": second["report_token"], "reason": "doxxing"},
            )
            assert bad_reason.status_code == 422

        async with async_session() as db:
            result = await db.execute(select(Report).where(Report.id == uuid.UUID(report_id)))
            row = result.scalar_one_or_none()
            assert row is not None
            assert row.reason == "harassment"
            assert str(row.room_id) == first["room_id"]
            assert row.reported_peer_id and row.reported_peer_id.startswith("p_")
