"""Experiments on a real fleet: the live orchestrator and real machines.

The harness in ``bench/harness`` starts its own agents on one host. This runs
against an orchestrator other people's machines have joined, and only ever
submits jobs and reads results through the public API -- nothing is simulated.
Each run writes one JSON file to ``bench/report/real/``; ``stats`` turns a set
of them into the tables for the paper.

    python -m bench.real.experiment scaling   --label n3 --jobs 12
    python -m bench.real.experiment placement --schedulers adaptive,round_robin --reps 10
    python -m bench.real.experiment recovery  --reps 10 --fault kill --victim node-08
    python -m bench.real.experiment stats

Connection: ORCH_URL (e.g. https://api.172.198.136.166.sslip.io), ORCH_USER and
ORCH_PASSWORD for an account on it.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import re
import statistics
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from bench.harness.client import BenchClient

REPORT_DIR = Path(__file__).resolve().parents[1] / "report" / "real"
TERMINAL = ("COMPLETED", "FAILED", "CANCELLED")


def _ts(value: str | None) -> float | None:
    return datetime.fromisoformat(value).timestamp() if value else None


def _spec(args: argparse.Namespace) -> dict[str, Any]:
    return {
        "dataset": args.dataset,
        "model": args.model,
        "epochs": args.epochs,
        "batch_size": args.batch_size,
        "learning_rate": args.lr,
        "world_size": args.world_size,
        "sync_every": args.sync_every,
    }


async def _client() -> BenchClient:
    return await BenchClient.login(
        base_url=os.environ["ORCH_URL"].rstrip("/"),
        username=os.environ["ORCH_USER"],
        password=os.environ["ORCH_PASSWORD"],
        timeout=60.0,
    )


async def _wait_all(
    client: BenchClient, job_ids: list[str], timeout: float
) -> list[dict[str, Any]]:
    deadline = time.monotonic() + timeout
    while True:
        jobs = [await client.job(j) for j in job_ids]
        done = sum(j["state"] in TERMINAL for j in jobs)
        print(f"  {done}/{len(jobs)} finished", flush=True)
        if done == len(jobs) or time.monotonic() > deadline:
            return jobs
        await asyncio.sleep(10)


def _job_record(job: dict[str, Any], names: dict[str, str]) -> dict[str, Any]:
    """What one job contributes to the results: times, placement, outcome."""
    submitted = _ts(job["submitted_at"])
    started, finished = _ts(job["started_at"]), _ts(job["finished_at"])
    nodes = sorted({names.get(lease["node_id"], lease["node_id"]) for lease in job["leases"]})
    return {
        "id": job["id"],
        "state": job["state"],
        "scheduler": job["scheduler_name"],
        "nodes": nodes,
        "attempts": job["current_lease_epoch"],
        "wait_s": started - submitted if started and submitted else None,
        "jct_s": finished - submitted if finished and submitted else None,
        "submitted": submitted,
        "finished": finished,
        "accuracy": (job.get("result") or {}).get("final_test_accuracy"),
    }


async def _fleet(client: BenchClient) -> tuple[list[dict[str, Any]], dict[str, str]]:
    nodes = await client.online_nodes()
    fleet = [
        {
            "name": n["name"],
            "gpus": [g["name"] for g in n["hardware"]["gpus"]],
            "cpu": n["hardware"]["cpu_model"],
            "cores": n["hardware"]["cores"],
            "enrolled_by": n.get("enrolled_by"),
        }
        for n in nodes
    ]
    names = {n["id"]: n["name"] for n in await client.nodes()}
    return fleet, names


def _save(kind: str, label: str, payload: dict[str, Any]) -> Path:
    REPORT_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S")
    path = REPORT_DIR / f"{stamp}-{kind}-{label}.json"
    path.write_text(json.dumps(payload, indent=1), encoding="utf-8")
    print(f"saved {path}")
    return path


async def scaling(args: argparse.Namespace) -> None:
    """Makespan of a fixed queue of jobs on however many machines are online."""
    client = await _client()
    try:
        fleet, names = await _fleet(client)
        print(f"{len(fleet)} machines online: {[f['name'] for f in fleet]}")
        ids = [
            (await client.submit(spec=_spec(args), scheduler_name=args.scheduler))["id"]
            for _ in range(args.jobs)
        ]
        jobs = await _wait_all(client, ids, args.timeout)
        records = [_job_record(j, names) for j in jobs]
        done = [r for r in records if r["state"] == "COMPLETED"]
        makespan = (
            max(r["finished"] for r in done) - min(r["submitted"] for r in records)
            if done else None
        )
        _save("scaling", args.label, {
            "kind": "scaling", "label": args.label, "machines": len(fleet), "fleet": fleet,
            "spec": _spec(args), "scheduler": args.scheduler, "jobs": records,
            "completed": len(done), "makespan_s": makespan,
            "jobs_per_hour": len(done) / makespan * 3600 if makespan else None,
        })
    finally:
        await client.aclose()


async def placement(args: argparse.Namespace) -> None:
    """One job at a time, schedulers interleaved, so each choice sees the same fleet."""
    client = await _client()
    try:
        fleet, names = await _fleet(client)
        records = []
        for rep in range(args.reps):
            for scheduler in args.schedulers.split(","):
                job = await client.submit(spec=_spec(args), scheduler_name=scheduler)
                (done,) = await _wait_all(client, [job["id"]], args.timeout)
                record = {"rep": rep, **_job_record(done, names)}
                print(f"  rep {rep} {scheduler}: {record['nodes']} jct={record['jct_s']}")
                records.append(record)
        _save("placement", args.label, {
            "kind": "placement", "label": args.label, "fleet": fleet,
            "spec": _spec(args), "jobs": records,
        })
    finally:
        await client.aclose()


def _steps_at_fault(logs: list[dict[str, Any]], fault_at: float) -> dict[str, Any]:
    """Where training had got to when the fault hit, from the checkpoint lines.

    ``last_checkpoint_step`` is recorded; ``est_step_at_fault`` extends it at the
    rate between the checkpoints before it, so it is an estimate, and it assumes
    the victim's clock agrees with this one.
    """
    marks = [
        (_ts(entry["ts"]), int(m[1]))
        for entry in logs
        if (m := re.search(r"checkpoint: wrote \S+ \(step=(\d+)", entry["line"]))
    ]
    before = [(ts, step) for ts, step in marks if ts is not None and ts <= fault_at]
    if not before:
        return {"last_checkpoint_step": None, "est_step_at_fault": None}
    (t0, s0), (t1, s1) = before[0], before[-1]
    rate = (s1 - s0) / (t1 - t0) if t1 > t0 else None
    return {
        "last_checkpoint_step": s1,
        "est_step_at_fault": round(s1 + rate * (fault_at - t1)) if rate else None,
    }


async def _start_on(
    client: BenchClient, args: argparse.Namespace, names: dict[str, str]
) -> dict[str, Any]:
    """Submit until a job is running on ``--victim`` (any machine if not given)."""
    for _ in range(6):
        job = await client.submit(spec=_spec(args), scheduler_name=args.scheduler)
        await client.wait_for_job_state(
            job["id"], states={"RUNNING"}, timeout_seconds=args.timeout
        )
        detail = await client.job(job["id"])
        if args.victim in (None, names.get(detail["leases"][-1]["node_id"])):
            return detail
        await client.cancel(job["id"])
    raise SystemExit(f"no job was placed on {args.victim}; try --scheduler round_robin")


async def recovery(args: argparse.Namespace) -> None:
    """A person stops the training machine at a random moment.

    ``--fault kill`` closes its agent; ``--fault cut`` only disconnects it, so it
    keeps training and comes back while its replacement is running. Times are
    from the server's records, relative to the operator's Enter key.
    """
    client = await _client()
    seed = args.seed if args.seed is not None else int(time.time())
    delays = random.Random(seed)
    cut = args.fault == "cut"
    action = "turn its Wi-Fi OFF" if cut else "CLOSE its agent window"
    trials: list[dict[str, Any]] = []
    try:
        fleet, names = await _fleet(client)
        print(f"online: {[f['name'] for f in fleet]}")
        try:
            for rep in range(args.reps):
                job = await _start_on(client, args, names)
                victim_id = job["leases"][-1]["node_id"]
                victim = names.get(victim_id, victim_id)
                delay = delays.uniform(args.min_delay, args.max_delay)
                print(f"\nrep {rep + 1}/{args.reps}: running on {victim}. Get ready there...")
                await asyncio.sleep(delay)
                await asyncio.to_thread(
                    input, f"\a>>> NOW: on {victim}, {action}. Press Enter at the same moment "
                )
                fault_at = time.time()

                deadline = time.monotonic() + args.timeout
                while True:
                    job = await client.job(job["id"])
                    resumed = [
                        e for e in job["events"] if "resumed_from_step" in e["detail"]
                        and (_ts(e["ts"]) or 0) > fault_at
                    ]
                    if resumed or job["state"] in TERMINAL or time.monotonic() > deadline:
                        break
                    await asyncio.sleep(2)
                if cut:
                    await asyncio.to_thread(
                        input, f"\a>>> Now turn Wi-Fi back ON on {victim}, then press Enter "
                    )
                    (job,) = await _wait_all(client, [job["id"]], args.timeout)
                logs = await client.logs(job["id"])
                if job["state"] not in TERMINAL:
                    await client.cancel(job["id"])

                after = [e for e in job["events"] if (_ts(e["ts"]) or 0) > fault_at]
                lost = next((e for e in after if e["to_state"] == "REASSIGNED"), None)
                lost_at = _ts(lost["ts"]) if lost else None
                running = next(
                    (_ts(e["ts"]) for e in after
                     if e["to_state"] == "RUNNING" and lost_at and (_ts(e["ts"]) or 0) > lost_at
                     and "resumed_from_step" not in e["detail"]), None)
                resumed_at = _ts(resumed[0]["ts"]) if resumed else None
                trials.append({
                    "rep": rep, "fault": args.fault, "victim": victim,
                    "survivor": names.get(job["leases"][-1]["node_id"]),
                    "delay_s": delay, "killed_at": fault_at,
                    "detect_s": lost_at - fault_at if lost_at else None,
                    "restart_s": running - fault_at if running else None,
                    "resumed_s": resumed_at - fault_at if resumed_at else None,
                    "resumed_from_step":
                        resumed[0]["detail"]["resumed_from_step"] if resumed else None,
                    **_steps_at_fault(logs, fault_at),
                    "detail": str(lost["detail"].get("message")) if lost else "",
                    **_job_record(job, names),
                })
                print(f"  {json.dumps({k: trials[-1][k] for k in _SHOWN})}")
                if not cut:
                    await asyncio.to_thread(
                        input, f">>> start the agent on {victim} again, wait until it is Online, "
                        "then press Enter "
                    )
        finally:
            # A session cut short still keeps the trials already done.
            if trials:
                _save("crash", args.label, {
                    "kind": "crash", "label": args.label, "fault": args.fault, "seed": seed,
                    "delay_range_s": [args.min_delay, args.max_delay],
                    "fleet": fleet, "spec": _spec(args), "trials": trials,
                })
    finally:
        await client.aclose()


_SHOWN = ("detect_s", "resumed_s", "last_checkpoint_step", "est_step_at_fault",
          "resumed_from_step", "attempts", "state")


def _summary(values: list[float]) -> str:
    if not values:
        return "n=0"
    mean = statistics.fmean(values)
    if len(values) < 2:
        return f"{mean:.1f} (n=1)"
    sd = statistics.stdev(values)
    half = 1.96 * sd / len(values) ** 0.5  # shortcut: normal approx, fine for n >= ~10
    return f"{mean:.1f} ± {sd:.1f} (95% CI ±{half:.1f}, n={len(values)})"


def stats(_args: argparse.Namespace) -> None:
    """Tables over every saved run: mean ± sd, and Mann-Whitney U against adaptive."""
    from scipy.stats import mannwhitneyu

    runs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(REPORT_DIR.glob("*.json"))]
    runs = [r for r in runs if "kind" in r]  # other evidence files share the directory
    print("\n## Scaling (throughput vs machines)")
    for run in (r for r in runs if r["kind"] == "scaling"):
        print(f"- {run['label']}: {run['machines']} machines, {run['completed']} jobs, "
              f"makespan {run['makespan_s'] or 0:.0f} s, {run['jobs_per_hour'] or 0:.1f} jobs/h")

    print("\n## Placement (job completion time, s)")
    by_scheduler: dict[str, list[float]] = {}
    for run in (r for r in runs if r["kind"] == "placement"):
        for job in run["jobs"]:
            if job["jct_s"] is not None and job["state"] == "COMPLETED":
                by_scheduler.setdefault(job["scheduler"], []).append(job["jct_s"])
    for name, values in sorted(by_scheduler.items()):
        line = f"- {name}: {_summary(values)}"
        base = by_scheduler.get("adaptive")
        if name != "adaptive" and base and len(base) > 1 and len(values) > 1:
            p = mannwhitneyu(base, values, alternative="less").pvalue
            line += f"; adaptive faster: p={p:.4f}"
        print(line)

    print("\n## Recovery")
    trials = [t for r in runs if r["kind"] in ("recovery", "crash") for t in r["trials"]]
    for key in ("detect_s", "restart_s", "resumed_s"):
        print(f"- {key}: {_summary([t[key] for t in trials if t[key] is not None])}")
    resumed = sum(t["resumed_from_step"] is not None for t in trials)
    print(f"- resumed from checkpoint: {resumed}/{len(trials)}")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("scaling", "placement", "recovery"):
        p = sub.add_parser(name)
        p.add_argument("--label", default="run")
        p.add_argument("--dataset", default="cifar10")
        p.add_argument("--model", default="small_cnn")
        p.add_argument("--epochs", type=int, default=2)
        p.add_argument("--batch-size", type=int, default=128)
        p.add_argument("--lr", type=float, default=0.001)
        p.add_argument("--world-size", type=int, default=1)
        p.add_argument("--sync-every", type=int, default=1)
        p.add_argument("--scheduler", default="adaptive")
        p.add_argument("--timeout", type=float, default=3600)
    sub.choices["scaling"].add_argument("--jobs", type=int, default=12)
    sub.choices["placement"].add_argument(
        "--schedulers", default="adaptive,adaptive_no_load,adaptive_no_reliability,"
        "adaptive_no_latency,least_loaded,round_robin")
    sub.choices["placement"].add_argument("--reps", type=int, default=10)
    sub.choices["recovery"].add_argument("--reps", type=int, default=5)
    sub.choices["recovery"].add_argument("--fault", choices=("kill", "cut"), default="kill")
    sub.choices["recovery"].add_argument("--victim", help="only accept jobs placed on this node")
    sub.choices["recovery"].add_argument("--min-delay", type=float, default=15)
    sub.choices["recovery"].add_argument("--max-delay", type=float, default=60)
    sub.choices["recovery"].add_argument("--seed", type=int, help="default: the current time")
    sub.choices["recovery"].set_defaults(epochs=8)
    sub.add_parser("stats")
    args = parser.parse_args()
    if args.command == "stats":
        stats(args)
    else:
        commands = {"scaling": scaling, "placement": placement, "recovery": recovery}
        asyncio.run(commands[args.command](args))


if __name__ == "__main__":
    main()
