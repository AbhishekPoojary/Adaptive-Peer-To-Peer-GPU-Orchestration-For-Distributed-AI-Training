"""The crash experiment accounts for every job it submits."""

from __future__ import annotations

import argparse
from typing import Any

import pytest

from bench.real.experiment import _start_on


class FakeClient:
    """Places job N on the Nth machine of a fixed list."""

    def __init__(self, placements: list[str]) -> None:
        self._placements = placements
        self._submitted = 0
        self.cancelled: list[str] = []

    async def submit(self, **_kwargs: Any) -> dict[str, Any]:
        self._submitted += 1
        return {"id": f"job-{self._submitted}"}

    async def wait_for_job_state(self, *_args: Any, **_kwargs: Any) -> None:
        return None

    async def job(self, job_id: str) -> dict[str, Any]:
        node = self._placements[int(job_id.split("-")[1]) - 1]
        return {"id": job_id, "leases": [{"node_id": node}]}

    async def cancel(self, job_id: str) -> None:
        self.cancelled.append(job_id)


def _args() -> argparse.Namespace:
    return argparse.Namespace(
        victim="node-03", scheduler="adaptive", timeout=1, dataset="cifar10",
        model="resnet18", epochs=1, batch_size=64, lr=0.1, world_size=1, sync_every=1,
    )


async def test_jobs_placed_on_another_machine_are_recorded_as_discarded() -> None:
    client = FakeClient(["b", "b", "a"])
    discarded: list[dict[str, Any]] = []

    job = await _start_on(
        client, _args(), {"a": "node-03", "b": "node-02"}, discarded  # type: ignore[arg-type]
    )

    assert job["id"] == "job-3"
    assert client.cancelled == ["job-1", "job-2"]
    assert discarded == [
        {"id": "job-1", "why": "placed on node-02, not node-03"},
        {"id": "job-2", "why": "placed on node-02, not node-03"},
    ]


async def test_giving_up_still_records_every_job() -> None:
    discarded: list[dict[str, Any]] = []
    with pytest.raises(SystemExit):
        await _start_on(
            FakeClient(["b"] * 6), _args(), {"b": "node-02"}, discarded  # type: ignore[arg-type]
        )
    assert len(discarded) == 6
