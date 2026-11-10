"""Anonymous Quick Match: pair two waiting sockets into a fresh room.

Zero-knowledge invariant: the server mints a random room auth secret, hashes it
and immediately discards it. Clients never need that secret — they receive
one-time join tokens and establish the real end-to-end key with XBF-MKC inside
the room. The relay never sees message plaintext.

Pairing is in-process (one backend per Oracle VM). Horizontal scaling would
need a Redis pub/sub rendezvous; see docs/BOTTLENECKS.md.
"""

import asyncio
import json
import logging
import secrets
import uuid
from collections import deque
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Deque, Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.websockets import WebSocketState
from ..config import settings
from ..database import async_session
from ..models import Room
from ..redis_client import redis_client
from ..security import (
    generate_join_token,
    hash_ip,
    hash_room_secret,
    is_allowed_ws_origin,
    now_utc,
)

logger = logging.getLogger("rantchit.match")
router = APIRouter()

REPORT_TOKEN_TTL_SECONDS = 60 * 60 * 24  # 24h to file a report after a match


@dataclass
class Waiter:
    ws: WebSocket
    peer_id: str
    ip_hash: str
    matched: asyncio.Event = field(default_factory=asyncio.Event)
    payload: Optional[dict] = None
    closed: bool = False


_waiting: Deque[Waiter] = deque()
_lock = asyncio.Lock()


def _client_ip_hash(ws: WebSocket) -> str:
    client = ws.client.host if ws.client else "127.0.0.1"
    return hash_ip(client)


async def _create_match_room(ip_hash: str) -> Room:
    """Create a throwaway room row. The plaintext auth secret is discarded."""
    opaque_secret = secrets.token_urlsafe(32)
    room = Room(
        id=uuid.uuid4(),
        secret_hash=hash_room_secret(opaque_secret),
        status="active",
        expires_at=now_utc() + timedelta(minutes=settings.MATCH_ROOM_TTL_MINUTES),
        max_participants=2,
        participant_count=0,
        ip_hash=ip_hash,
    )
    async with async_session() as db:
        db.add(room)
        await db.commit()
        await db.refresh(room)
    return room


async def _issue_join_token(room_id: str) -> str:
    token = generate_join_token()
    await redis_client.set(f"room:{room_id}:token:{token}", "valid", ex=120)
    return token


async def _issue_report_token(room_id: str, reporter_peer_id: str, reported_peer_id: str, ip_hash: str) -> str:
    token = secrets.token_urlsafe(32)
    value = json.dumps(
        {
            "room_id": room_id,
            "reporter_peer_id": reporter_peer_id,
            "reported_peer_id": reported_peer_id,
            "ip_hash": ip_hash,
        }
    )
    await redis_client.set(f"match:report:{token}", value, ex=REPORT_TOKEN_TTL_SECONDS)
    return token


async def _establish(first: Waiter, second: Waiter) -> None:
    """Create the shared room and hand each side its own token."""
    room = await _create_match_room(second.ip_hash)
    room_id = str(room.id)
    first_token = await _issue_join_token(room_id)
    second_token = await _issue_join_token(room_id)
    first_report = await _issue_report_token(room_id, first.peer_id, second.peer_id, first.ip_hash)
    second_report = await _issue_report_token(room_id, second.peer_id, first.peer_id, second.ip_hash)

    # Shared KDF salt for the in-room XBF-MKC handshake. Knowing it is not
    # enough to decrypt: the AES key still needs each side's ephemeral ECDH
    # private key, which never leaves the client.
    session_secret = secrets.token_urlsafe(32)

    safety = {
        "age_gate": True,
        "report_available": True,
        "ttl_minutes": settings.MATCH_ROOM_TTL_MINUTES,
        "max_participants": 2,
    }

    first.payload = {
        "type": "matched",
        "match_id": room_id,
        "room_id": room_id,
        "token": first_token,
        "report_token": first_report,
        "session_secret": session_secret,
        "role": "host",
        "expires_at": room.expires_at.isoformat(),
        "safety": safety,
    }
    second.payload = {
        "type": "matched",
        "match_id": room_id,
        "room_id": room_id,
        "token": second_token,
        "report_token": second_report,
        "session_secret": session_secret,
        "role": "guest",
        "expires_at": room.expires_at.isoformat(),
        "safety": safety,
    }
    first.matched.set()
    logger.info(f"Quick match {room_id}: {first.peer_id} + {second.peer_id}")


async def _drop(waiter: Waiter) -> None:
    async with _lock:
        try:
            _waiting.remove(waiter)
        except ValueError:
            pass


@router.websocket("/ws/match")
async def websocket_match(websocket: WebSocket):
    origin = websocket.headers.get("origin")
    if not is_allowed_ws_origin(origin):
        logger.warning(f"Rejected match websocket origin: {origin!r}")
        await websocket.close(code=1008, reason="Invalid origin")
        return

    if not settings.QUICK_MATCH_ENABLED:
        await websocket.close(code=1013, reason="Quick match is disabled")
        return

    await websocket.accept()
    me = Waiter(
        ws=websocket,
        peer_id=f"p_{secrets.token_hex(4)}",
        ip_hash=_client_ip_hash(websocket),
    )

    partner: Optional[Waiter] = None
    async with _lock:
        while _waiting and (
            _waiting[0].closed or _waiting[0].ws.client_state != WebSocketState.CONNECTED
        ):
            _waiting.popleft()
        if _waiting:
            partner = _waiting.popleft()
        else:
            _waiting.append(me)

    if partner is not None:
        try:
            await _establish(partner, me)
            await websocket.send_json(me.payload)
        except Exception as e:
            logger.error(f"Quick match setup failed: {e}")
            try:
                await websocket.send_json({"type": "error", "code": "match_failed"})
                await partner.ws.send_json({"type": "error", "code": "match_failed"})
            except Exception:
                pass
            partner.matched.set()
        finally:
            me.closed = True
        try:
            await websocket.close(code=1000, reason="Matched")
        except Exception:
            pass
        return

    position = len(_waiting)
    try:
        await websocket.send_json({"type": "queued", "position": position, "peer_id": me.peer_id})
    except Exception:
        me.closed = True
        await _drop(me)
        return

    loop = asyncio.get_event_loop()
    deadline = loop.time() + settings.MATCH_QUEUE_TIMEOUT_SECONDS
    recv_task: Optional[asyncio.Task] = None
    try:
        # Race the match event against the socket so a client that walks away
        # is evicted immediately instead of being paired while "waiting".
        recv_task = asyncio.create_task(websocket.receive())
        while not me.matched.is_set():
            remaining = deadline - loop.time()
            if remaining <= 0:
                await _drop(me)
                await websocket.send_json({"type": "timeout"})
                await websocket.close(code=1000, reason="No one available")
                return

            match_task = asyncio.create_task(me.matched.wait())
            done, pending = await asyncio.wait(
                {match_task, recv_task},
                timeout=min(5.0, remaining),
                return_when=asyncio.FIRST_COMPLETED,
            )
            if match_task in done:
                break
            match_task.cancel()

            if recv_task in done:
                try:
                    message = recv_task.result()
                except Exception:
                    await _drop(me)
                    return
                if message.get("type") == "websocket.disconnect":
                    await _drop(me)
                    return
                recv_task = asyncio.create_task(websocket.receive())
            else:
                try:
                    await websocket.send_json({"type": "queued", "position": 1, "heartbeat": True})
                except Exception:
                    await _drop(me)
                    return

        await websocket.send_json(me.payload or {"type": "error", "code": "match_failed"})
        await websocket.close(code=1000, reason="Matched")
    except WebSocketDisconnect:
        logger.info(f"Matched peer left the queue: {me.peer_id}")
    except Exception as e:
        logger.warning(f"Quick match socket error for {me.peer_id}: {e}")
    finally:
        me.closed = True
        if recv_task is not None and not recv_task.done():
            recv_task.cancel()
        await _drop(me)


async def matchmaking_depth() -> int:
    async with _lock:
        return sum(1 for w in _waiting if not w.closed)
