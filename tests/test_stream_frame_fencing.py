"""Every log/metric frame is fenced, not only the connection (ADR-002).

A superseded agent whose WebSocket stayed open used to keep writing: the epoch
was checked once, at connect. These drive the real ``lease_stream`` handler
over a real Postgres; only the socket itself is a stub, so that a lease can be
superseded between two frames of one open connection.
"""

from __future__ import annotations

import json
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi import WebSocketDisconnect
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from orchestrator.api.streaming import CLOSE_STALE_EPOCH, lease_stream
from orchestrator.core.config import get_settings
from orchestrator.core.db import get_sessionmaker
from orchestrator.models.lease import Lease, LeaseState
from orchestrator.models.training import TrainingLogLine
from orchestrator.services.leases import sweep_expired_leases
from orchestrator.services.scheduling import run_scheduler_pass
from tests.helpers import (
    auth_headers,
    register_new_node,
    schedule_single_rank_job,
    send_heartbeat,
)

Step = str | Callable[[], Awaitable[None]]


class StubWebSocket:
    """Delivers log lines in order, running any callable placed between them."""

    def __init__(self, token: str, steps: list[Step]) -> None:
        self.headers = {"authorization": f"Bearer {token}"}
        self._steps = list(steps)
        self.closed_with: int | None = None

    async def accept(self) -> None:
        pass

    async def close(self, code: int = 1000, reason: str = "") -> None:
        self.closed_with = code

    async def receive_text(self) -> str:
        while self._steps:
            step = self._steps.pop(0)
            if isinstance(step, str):
                return json.dumps({"type": "log", "stream": "stdout", "line": step})
            await step()
        raise WebSocketDisconnect(1000)


async def _claimed(
    api_client: AsyncClient, session: AsyncSession
) -> tuple[uuid.UUID, str, dict[str, Any]]:
    reg, _key = await register_new_node(api_client, with_gpu=True)
    node_id, token = reg["node_id"], reg["access_token"]
    await send_heartbeat(api_client, node_id=node_id, token=token, gpu_util=5.0)
    schedule_single_rank_job(session, node_id=uuid.UUID(node_id), submitted_by="frame-test")
    await session.commit()
    resp = await api_client.post(f"/nodes/{node_id}/leases/claim", headers=auth_headers(token))
    return uuid.UUID(node_id), token, resp.json()["lease"]


async def _stream(
    node_id: uuid.UUID, token: str, lease: dict[str, Any], steps: list[Step]
) -> StubWebSocket:
    socket = StubWebSocket(token, steps)
    async with get_sessionmaker()() as streaming:
        await lease_stream(
            socket,  # type: ignore[arg-type]
            node_id=node_id,
            lease_id=uuid.UUID(lease["id"]),
            epoch=lease["lease_epoch"],
            session=streaming,
            settings=get_settings(),
        )
    return socket


async def _lines(session: AsyncSession) -> list[str]:
    rows = await session.execute(select(TrainingLogLine.line).order_by(TrainingLogLine.id))
    return list(rows.scalars())


async def _expire(session: AsyncSession, lease: dict[str, Any]) -> None:
    await session.execute(
        update(Lease)
        .where(Lease.id == uuid.UUID(lease["id"]))
        .values(expires_at=datetime.now(UTC) - timedelta(seconds=1))
    )
    await session.commit()
    assert await sweep_expired_leases(session, settings=get_settings()) == 1
    await session.commit()


@pytest.mark.parametrize("rescheduled", [False, True], ids=["expired", "reassigned"])
async def test_an_open_stream_is_cut_off_once_its_lease_is_lost(
    api_client: AsyncClient, session: AsyncSession, rescheduled: bool
) -> None:
    node_id, token, lease = await _claimed(api_client, session)

    async def lose_the_lease() -> None:
        await _expire(session, lease)
        if rescheduled:
            assert await run_scheduler_pass(session, settings=get_settings()) == 1
            await session.commit()

    socket = await _stream(node_id, token, lease, ["before", lose_the_lease, "after"])
    assert await _lines(session) == ["before"]
    assert socket.closed_with == CLOSE_STALE_EPOCH


@pytest.mark.parametrize("state", [LeaseState.COMPLETED, LeaseState.FAILED])
async def test_the_last_lines_of_a_finished_attempt_are_kept(
    api_client: AsyncClient, session: AsyncSession, state: LeaseState
) -> None:
    """The agent reports the result over REST while its last frames may still be
    in flight; finishing is not being replaced."""
    node_id, token, lease = await _claimed(api_client, session)

    async def finish() -> None:
        await session.execute(
            update(Lease).where(Lease.id == uuid.UUID(lease["id"])).values(state=state)
        )
        await session.commit()

    socket = await _stream(node_id, token, lease, ["before", finish, "last words"])
    assert await _lines(session) == ["before", "last words"]
    assert socket.closed_with is None
