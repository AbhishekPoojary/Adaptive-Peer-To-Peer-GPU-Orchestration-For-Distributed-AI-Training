# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""NEW VALIDATION: the deployed placement policy against a plain MCT rule.

Calls the shipped functions (score_candidates, _defer_to_busy) with the inputs recorded in
20261223-decisions.json for the 16 decisions of the five-machine run, and draws job times
from that run's measured completion times. Simulation, not a fleet experiment. Fixed seeds.
Writes revision/results/mct_baseline.json.
"""

import json
import random
import statistics as st
import sys
import uuid
from collections import Counter
from glob import glob
from itertools import product
from pathlib import Path
from types import SimpleNamespace as NS

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from orchestrator.models.job import Job
from orchestrator.schedulers.adaptive import CandidateReliability, score_candidates, select_best
from orchestrator.services.scheduling import _defer_to_busy

REAL = ROOT / "bench/report/real"
dec = [
    d
    for d in json.loads((REAL / "20261223-decisions.json").read_text(encoding="utf-8"))["decisions"]
    if "placement-lab5" in d["run_file"]
]
runs = json.loads(Path(glob(str(REAL / "*placement-lab5.json"))[0]).read_text(encoding="utf-8"))[
    "jobs"
]
JCT = {}
for j in runs:
    JCT.setdefault(j["nodes"][-1], []).append(j["jct_s"])
MEAN = {n: st.fmean(v) for n, v in JCT.items()}
ID = {n: uuid.uuid5(uuid.NAMESPACE_DNS, n) for n in MEAN}
NAME = {v: k for k, v in ID.items()}


def cand(c):
    snap = NS(
        node=NS(id=ID[c["node_name"]], name=c["node_name"]),
        latest_sample=NS(gpu=None, cpu_percent=c["raw_util"], rtt_ewma_ms=c["raw_rtt_ewma_ms"]),
    )
    return CandidateReliability(
        snap, c["weighted_success"], c["weighted_failure"], c["raw_samples_per_second"]
    )


def pick(cs, w=(1, 1, 0.5, 1)):
    return select_best(
        score_candidates(
            [cand(c) for c in cs], alpha=w[0], beta=w[1], gamma=w[2], delta=w[3], wilson_z=1.96
        )
    ).snapshot.node.name


out = {"machine_mean_s": MEAN, "machine_n": {n: len(v) for n, v in JCT.items()}}
full = [pick(d["candidates"]) for d in dec]
out["full_score_choices"] = Counter(full)
out["reproduces_logged_choice"] = [
    sum(
        pick(d["candidates"], d["weights"])
        == next(c["node_name"] for c in d["candidates"] if c["was_selected"])
        for d in dec
    ),
    len(dec),
]
def exp(ch):
    return st.fmean(MEAN[n] for n in ch)
out["idle_fleet"] = {
    "score_expected_s": exp(full),
    "mct_expected_s": exp(
        [min(d["candidates"], key=lambda c: MEAN[c["node_name"]])["node_name"] for d in dec]
    ),
    "speed_only_choices": Counter(pick(d["candidates"], (0, 0, 0, 1)) for d in dec),
}
grid = []
for b, g in product((0, 0.1, 0.25, 0.5, 1), (0, 0.1, 0.25, 0.5)):
    ch = [pick(d["candidates"], (1, b, g, 1)) for d in dec]
    grid.append(
        {
            "beta": b,
            "gamma": g,
            "expected_s": exp(ch),
            "on_fastest": sum(n == "node-14" for n in ch),
        }
    )
out["weight_grid_alpha1_delta1"] = grid


# queues on the five-machine fleet; recorded inputs are resampled per pass
def queue(n, policy, seed):
    rng = random.Random(seed)
    draws = {m: [rng.choice(JCT[m]) for _ in range(n)] for m in JCT}
    free = dict.fromkeys(JCT, 0.0)
    expect = dict(free)
    now = 0.0
    left = n
    end = 0.0
    done = []
    used = Counter()
    job = Job(spec={"model": "cnn", "dataset": "cifar10", "epochs": 1})
    kind = ("cnn", "cifar10")
    per = {(ID[m], kind): MEAN[m] for m in JCT}
    while left:
        cs = {c["node_name"]: c for c in rng.choice(dec)["candidates"]}
        idle = [m for m in JCT if free[m] <= now]
        fi = {ID[m]: max(expect[m] - now, 0) for m in JCT if m not in idle}
        for _ in range(left):
            if not idle:
                break
            if policy != "score_greedy":
                w = _defer_to_busy(job, [NS(node=NS(id=ID[m])) for m in idle], fi, per)
                if w is not None:
                    fi[w] += MEAN[NAME[w]]
                    continue
            m = min(idle, key=MEAN.get) if policy == "mct" else pick([cs[x] for x in idle])
            t = draws[m].pop()
            free[m] = now + t
            expect[m] = now + MEAN[m]
            fi[ID[m]] = MEAN[m]
            end = max(end, free[m])
            done.append(free[m])
            used[m] += 1
            idle.remove(m)
            left -= 1
        if left:
            now = min(t for t in free.values() if t > now)
    return end, st.fmean(done)


q = out["queues"] = {}
for n in range(1, 41):
    r = {
        p: [queue(n, p, 1000 * n + k) for k in range(200)]
        for p in ("score_greedy", "deployed", "mct")
    }
    q[n] = {
        p: {"makespan": st.fmean(x[0] for x in v), "mean_jct": st.fmean(x[1] for x in v)}
        for p, v in r.items()
    }
for lo, hi in ((1, 9), (10, 40), (1, 40)):
    rel = [1 - q[n]["mct"]["makespan"] / q[n]["deployed"]["makespan"] for n in range(lo, hi + 1)]
    gr = [
        1 - q[n]["deployed"]["makespan"] / q[n]["score_greedy"]["makespan"]
        for n in range(lo, hi + 1)
    ]
    out[f"summary_{lo}_{hi}"] = {
        "mct_shorter_than_deployed_mean": st.fmean(rel),
        "min": min(rel),
        "max": max(rel),
        "deferral_vs_greedy_mean": st.fmean(gr),
        "deferral_worst": min(gr),
        "deferral_slower_by_1pct_at": [
            n for n, x in zip(range(lo, hi + 1), gr, strict=False) if x < -0.01
        ],
        "jct_mct_vs_deployed_mean": st.fmean(
            1 - q[n]["mct"]["mean_jct"] / q[n]["deployed"]["mean_jct"] for n in range(lo, hi + 1)
        ),
    }
(ROOT / "revision/results/mct_baseline.json").write_text(json.dumps(out, indent=1))
for k, v in out.items():
    if k == "queues":
        for n, r in v.items():
            print(n, {p: (round(x["makespan"], 1), round(x["mean_jct"], 1)) for p, x in r.items()})
    elif isinstance(v, list) and k.startswith("weight"):
        [print(x) for x in v]
    else:
        print(k, v)
