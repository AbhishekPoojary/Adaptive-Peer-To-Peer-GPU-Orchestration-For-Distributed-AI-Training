"""Every number and figure in the manuscript, computed from bench/report/real.

    python docs/paper/analysis.py

Writes docs/paper/figures/*.png and docs/paper/numbers.json. Nothing here is
typed in by hand: re-running it on the same files gives the same paper numbers.
"""

from __future__ import annotations

import csv
import json
import math
import os
import statistics as st
from collections import Counter
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from scipy.stats import mannwhitneyu, wilcoxon  # noqa: E402
from scipy.stats import t as student_t

ROOT = Path(__file__).resolve().parents[2]
REAL = ROOT / "bench" / "report" / "real"
OUT = Path(__file__).resolve().parent
FIG = OUT / "figures"
FIG.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "serif", "font.size": 9, "figure.dpi": 200})


def summary(values: list[float]) -> dict[str, float]:
    """Mean, sd and a 95% confidence half-width from the t-distribution.

    With n = 10 the normal approximation (1.96) understates the interval by
    about 13%; t(0.975, n-1) is the correct multiplier for a sample mean.
    """
    n = len(values)
    sd = st.stdev(values) if n > 1 else 0.0
    half = student_t.ppf(0.975, n - 1) * sd / math.sqrt(n) if n > 1 else 0.0
    return {
        "n": n,
        "mean": st.fmean(values),
        "sd": sd,
        "ci95": float(half),
        "median": st.median(values),
        "min": min(values),
        "max": max(values),
    }


numbers: dict[str, object] = {}

# --- Placement and ablation -------------------------------------------------
# The 12 Oct two-machine run, selected by label so later placement files (the
# lab session) cannot silently replace it.
PLACEMENT_LABEL = "placement2gpu-cpu"
placement = next(
    json.loads(f.read_text(encoding="utf-8"))
    for f in sorted(REAL.glob("*placement*.json"))
    if json.loads(f.read_text(encoding="utf-8"))["label"] == PLACEMENT_LABEL
)
jct: dict[str, list[float]] = {}
on_gpu: dict[str, int] = {}
for job in placement["jobs"]:
    jct.setdefault(job["scheduler"], []).append(job["jct_s"])
    on_gpu[job["scheduler"]] = on_gpu.get(job["scheduler"], 0) + ("node-03" in job["nodes"])
order = [
    "adaptive",
    "adaptive_no_load",
    "adaptive_no_reliability",
    "adaptive_no_latency",
    "adaptive_no_speed",
    "least_loaded",
    "round_robin",
]


def holm(ps: dict[str, float]) -> dict[str, float]:
    """Holm step-down adjusted p-values."""
    out, running = {}, 0.0
    for k, (name, p) in enumerate(sorted(ps.items(), key=lambda kv: kv[1])):
        running = max(running, min(1.0, (len(ps) - k) * p))
        out[name] = running
    return out


numbers["placement"] = {
    s: {
        **summary(jct[s]),
        "on_gpu": on_gpu[s],
        "p_vs_adaptive": None
        if s == "adaptive"
        else mannwhitneyu(jct["adaptive"], jct[s], alternative="less").pvalue,
    }
    for s in order
}
for _s, _p in holm(
    {
        s: v["p_vs_adaptive"]
        for s, v in numbers["placement"].items()  # type: ignore[attr-defined]
        if v["p_vs_adaptive"] is not None
    }
).items():
    numbers["placement"][_s]["p_holm"] = _p  # type: ignore[index]
# Per-machine job time in the same run: the measured gap between the GPU laptop
# and the CPU-only laptop, end to end (start-up and data loading included). The
# raw files hold no throughput, so the paper quotes this ratio, not images/s.
per_machine: dict[str, list[float]] = {}
for job in placement["jobs"]:
    per_machine.setdefault(job["nodes"][-1], []).append(job["jct_s"])
numbers["per_machine_jct"] = {n: summary(v) for n, v in sorted(per_machine.items())}
numbers["gpu_cpu_jct_ratio"] = (
    numbers["per_machine_jct"]["node-02"]["median"]  # type: ignore[index]
    / numbers["per_machine_jct"]["node-03"]["median"]
)  # type: ignore[index]
labels = {
    "adaptive": "Adaptive (full)",
    "adaptive_no_load": "Adaptive w/o load",
    "adaptive_no_reliability": "Adaptive w/o reliability",
    "adaptive_no_latency": "Adaptive w/o latency",
    "adaptive_no_speed": "Adaptive w/o speed",
    "least_loaded": "Least loaded",
    "round_robin": "Round robin",
}
fig, ax = plt.subplots(figsize=(3.5, 2.3))
means = [numbers["placement"][s]["mean"] for s in order]  # type: ignore[index]
cis = [numbers["placement"][s]["ci95"] for s in order]  # type: ignore[index]
colors = ["#1f4e79"] + ["#7fa7cf"] * 4 + ["#bbbbbb"] * 2
ax.barh(range(len(order)), means, xerr=cis, color=colors, capsize=2, linewidth=0)
ax.set_yticks(range(len(order)), [labels[s] for s in order], fontsize=7)
ax.invert_yaxis()
ax.set_xlabel("Job completion time (s)")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.4)
fig.savefig(FIG / "fig_placement.png")
plt.close(fig)

# --- Failure recovery -------------------------------------------------------
trials = [
    t
    for f in REAL.glob("*recovery*.json")
    for t in json.loads(f.read_text(encoding="utf-8"))["trials"]
]
numbers["recovery"] = {
    k: summary([t[k] for t in trials]) for k in ("detect_s", "restart_s", "resumed_s")
}
numbers["recovery"]["resumed_from_checkpoint"] = sum(  # type: ignore[index]
    t["resumed_from_step"] is not None for t in trials
)
numbers["recovery"]["trials"] = len(trials)  # type: ignore[index]
numbers["recovery"]["resumed_steps"] = sorted(t["resumed_from_step"] for t in trials)  # type: ignore[index]
# Which mechanism declared the failure: the detector, or expiry of the lease?
by_path = {
    "detector": [t["detect_s"] for t in trials if "suspicion" in t["detail"]],
    "lease": [t["detect_s"] for t in trials if "expired" in t["detail"]],
}
assert sum(map(len, by_path.values())) == len(trials)
numbers["recovery"]["by_path"] = {k: summary(v) for k, v in by_path.items()}  # type: ignore[index]
numbers["recovery"]["third_attempt"] = sum(t["attempts"] > 2 for t in trials)  # type: ignore[index]
fig, ax = plt.subplots(figsize=(3.5, 1.9))
data = [[t[k] for t in trials] for k in ("detect_s", "restart_s", "resumed_s")]
ax.boxplot(data, vert=False, widths=0.5, medianprops={"color": "#1f4e79"})
ticks = ["Failure\ndetected", "Restarted\non survivor", "Resumed from\ncheckpoint"]
ax.set_yticks([1, 2, 3], ticks, fontsize=7)
ax.set_xlabel("Seconds after the machine was killed")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.4)
fig.savefig(FIG / "fig_recovery.png")
plt.close(fig)

# --- Crash tests of 30 Dec: randomised kills and network cuts ---------------
# Times count from the last heartbeat received, on the coordinator's clock, so
# they are kept apart from the October trials, which count from the kill.
def crash(label: str) -> dict[str, object]:
    d = json.loads(next(REAL.glob(f"20261230*-crash-{label}.json")).read_text(encoding="utf-8"))
    ts = d["trials"]
    steps = d["spec"]["epochs"] * math.ceil(50_000 / d["spec"]["batch_size"])
    lost = [t["est_step_at_fault"] - t["resumed_from_step"] for t in ts]
    paths = {
        "detector": [t["detect_s"] for t in ts if "suspicion" in t["detail"]],
        "lease": [t["detect_s"] for t in ts if "expired" in t["detail"]],
    }
    assert sum(map(len, paths.values())) == len(ts)
    assert all(t["resumed_from_step"] is not None and t["attempts"] == 2 for t in ts)
    return {
        **{k: summary([t[k] for t in ts]) for k in ("detect_s", "restart_s", "resumed_s")},
        "trials": len(ts),
        "delay_range_s": d["delay_range_s"],
        "by_path": {k: summary(v) for k, v in paths.items() if v},
        "steps_total": steps,
        "steps_lost": summary(lost),
        "discarded": len(d["discarded"]),
        "completed": sum(t["state"] == "COMPLETED" for t in ts),
        "accuracy": [t["accuracy"] for t in ts if t["accuracy"] is not None],
    }


up = json.loads((REAL / "20261230-checkpoint-uploads.json").read_text(encoding="utf-8"))["leases"]
up = [r for r in up if not r["practice"]]
replaced = [r for r in up if r["replaced"]]
assert not any(
    r["accepted_after_first_refusal"] or r["accepted_after_next_attempt_began"] for r in up
)
numbers["crash"] = {
    "kill": crash("kill"),
    "cut": crash("cut"),
    "replaced_attempts": len(replaced),
    "replaced_refused": sorted((r["refused"] for r in replaced if r["refused"]), reverse=True),
}

# --- Scaling (makespan of a 12-job queue) -----------------------------------
scaling = {}
for f in sorted(REAL.glob("*scaling*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    if d["completed"] == 12:
        scaling[d["label"]] = {
            "machines": d["machines"],
            "makespan_s": d["makespan_s"],
            "scheduler": d["scheduler"],
            "extra_attempts": sum(j["attempts"] - 1 for j in d["jobs"]),
            "per_node": dict(Counter(j["nodes"][-1] for j in d["jobs"])),
        }
numbers["scaling"] = scaling

# --- Minimum completion time vs greedy (paired runs, 3+ machines) ---------------
# Runs are labelled "<MCT_PREFIX>-<scheduler>-r<k>", e.g. "mct-adaptive-r1"; see
# docs/paper/LAB_RUNBOOK.md. Pairs are matched by repeat number, never by order.
MCT_PREFIX = os.environ.get("MCT_PREFIX", "mctlab")
mct_runs = {
    s: [
        scaling[f"{MCT_PREFIX}-{s}-r{r}"]
        for r in range(1, 11)
        if f"{MCT_PREFIX}-{s}-r{r}" in scaling
        and f"{MCT_PREFIX}-{'adaptive_no_defer' if s == 'adaptive' else 'adaptive'}-r{r}" in scaling
    ]
    for s in ("adaptive", "adaptive_no_defer")
}
pairs = [
    (a["makespan_s"], g["makespan_s"])
    for a, g in zip(mct_runs["adaptive"], mct_runs["adaptive_no_defer"], strict=False)
]
if pairs:
    numbers["mct"] = {
        "mct": summary([a for a, _ in pairs]),
        "greedy": summary([g for _, g in pairs]),
        "pairs": len(pairs),
        "mct_faster_in": sum(a < g for a, g in pairs),
        "p_wilcoxon": wilcoxon(
            [a for a, _ in pairs], [g for _, g in pairs], alternative="less"
        ).pvalue
        if len(pairs) > 1
        else None,
        "p_two_sided": wilcoxon([a for a, _ in pairs], [g for _, g in pairs]).pvalue
        if len(pairs) > 1
        else None,
        "reduction_mean": 1 - sum(a for a, _ in pairs) / sum(g for _, g in pairs),
        "diff": summary([g - a for a, g in pairs]),
        "mean_jct": {
            s: summary(
                [
                    st.fmean(
                        j["jct_s"]
                        for j in json.loads(
                            next(REAL.glob(f"*scaling-{MCT_PREFIX}-{s}-r{r}.json")).read_text(
                                encoding="utf-8"
                            )
                        )["jobs"]
                    )
                    for r in range(1, len(pairs) + 1)
                ]
            )
            for s in ("adaptive", "adaptive_no_defer")
        },
        "jobs": sum(sum(r["per_node"].values()) for runs in mct_runs.values() for r in runs),
        "machines": sorted({m for runs in mct_runs.values() for r in runs for m in r["per_node"]}),
        "per_run": {
            s: [
                {
                    "makespan_s": r["makespan_s"],
                    "per_node": r["per_node"],
                    "extra_attempts": r["extra_attempts"],
                }
                for r in runs
            ]
            for s, runs in mct_runs.items()
        },
    }

# --- Deferral at other queue lengths: a simulation calibrated on the paired runs ---
# Each machine's turnaround (finish to finish, so polling and placement delay are
# included) is resampled from the ten measured runs. Policies decide on the mean,
# as the coordinator does; every policy sees the same draws.
import random as _random  # noqa: E402

turn: dict[str, list[float]] = {}
for f in sorted(REAL.glob(f"*scaling-{MCT_PREFIX}-*.json")):
    d = json.loads(f.read_text(encoding="utf-8"))
    ends: dict[str, list[float]] = {}
    for j in d["jobs"]:
        ends.setdefault(j["nodes"][-1], []).append(j["finished"])
    t0 = min(j["submitted"] for j in d["jobs"])
    for n, e in ends.items():
        e = [t0, *sorted(e)]
        turn.setdefault(n, []).extend(b - a for a, b in zip(e, e[1:], strict=False))
mean_turn = {n: st.fmean(v) for n, v in turn.items()}


def simulate(jobs: int, defer: bool, machines: list[str], rng: _random.Random) -> float:
    """Makespan of a queue under greedy or minimum-completion-time placement."""
    draws = {m: [rng.choice(turn[m]) for _ in range(jobs)] for m in machines}
    free = dict.fromkeys(machines, 0.0)  # actual time each machine frees up
    expect = dict.fromkeys(machines, 0.0)  # when the coordinator expects it to
    now, left, end = 0.0, jobs, 0.0
    while left:
        idle = [m for m in machines if free[m] <= now]
        proj = {m: max(expect[m], now) for m in machines if m not in idle}
        waiting = left
        while waiting and idle:
            best = min(idle, key=lambda m: mean_turn[m])
            if defer and proj:
                b = min(proj, key=lambda m: proj[m] + mean_turn[m])
                if proj[b] + mean_turn[b] < now + mean_turn[best]:
                    proj[b] += mean_turn[b]
                    waiting -= 1
                    continue
            free[best] = now + draws[best].pop()
            expect[best] = proj[best] = now + mean_turn[best]
            end = max(end, free[best])
            idle.remove(best)
            waiting -= 1
            left -= 1
        if left:
            now = min(t for t in free.values() if t > now)
    return end


SIM_REPS, SIM_N = 400, list(range(4, 41))
fast_only = [m for m in turn if m not in {"node-02"}]
sim = {}
for n_jobs in SIM_N:
    runs = {"greedy": [], "deferral": [], "fast_only": []}
    for rep in range(SIM_REPS):
        for name, (dfr, ms) in {
            "greedy": (False, list(turn)),
            "deferral": (True, list(turn)),
            "fast_only": (False, fast_only),
        }.items():
            runs[name].append(simulate(n_jobs, dfr, ms, _random.Random(1000 * n_jobs + rep)))
    sim[n_jobs] = {k: st.fmean(v) for k, v in runs.items()}
    sim[n_jobs]["reduction"] = 1 - sim[n_jobs]["deferral"] / sim[n_jobs]["greedy"]
red = [sim[n]["reduction"] for n in range(10, 41)]
numbers["queue_sim"] = {
    "turnaround": {n: summary(v) for n, v in sorted(turn.items())},
    "reps": SIM_REPS,
    "by_jobs": {str(n): v for n, v in sim.items()},
    "mean_reduction_10_40": st.fmean(red),
    "median_reduction_10_40": st.median(red),
    "min_reduction": min(red),
    "max_reduction": max(red),
    "below_5pct": sum(r < 0.05 for r in red),
    "lengths": len(red),
}

# --- Placement on five machines (23 Dec), and what each term did ------------------
CPU_NODES = {"node-02", "node-06", "node-07"}
p5 = json.loads(next(REAL.glob("*placement-lab5.json")).read_text(encoding="utf-8"))["jobs"]
order5 = ["adaptive", "adaptive_no_speed", "least_loaded", "round_robin"]
j5 = {s: [j["jct_s"] for j in p5 if j["scheduler"] == s] for s in order5}
pr5 = {s: mannwhitneyu(j5["adaptive"], j5[s], alternative="less").pvalue for s in order5[1:]}
h5 = holm(pr5)
numbers["placement5"] = {
    s: {
        **summary(j5[s]),
        "p_vs_adaptive": pr5.get(s),
        "p_holm": h5.get(s),
        "extra_attempts": sum(j["attempts"] - 1 for j in p5 if j["scheduler"] == s),
        "per_node": dict(Counter(j["nodes"][-1] for j in p5 if j["scheduler"] == s)),
    }
    for s in order5
}
node5: dict[str, list[float]] = {}
for j in p5:
    node5.setdefault(j["nodes"][-1], []).append(j["jct_s"])
numbers["placement5_per_machine"] = {n: summary(v) for n, v in sorted(node5.items())}
# Round-robin shares its rotation state with the interleaved strategies, so its turn
# falls on whichever machine they avoid. An even rotation would give the mean of the
# per-machine means.
numbers["fair_rotation"] = {
    "two": st.fmean(v["mean"] for v in numbers["per_machine_jct"].values()),  # type: ignore[attr-defined]
    "five": st.fmean(v["mean"] for v in numbers["placement5_per_machine"].values()),
}  # type: ignore[attr-defined]

# Replay of the logged decisions: which machine would each reduced score have
# chosen from exactly the same recorded inputs?
dec = [
    d
    for d in json.loads((REAL / "20261223-decisions.json").read_text(encoding="utf-8"))["decisions"]
    if "placement-lab5" in d["run_file"]
]


def choose(cands: list[dict], w: tuple[float, float, float, float]) -> str:
    return min(
        cands,
        key=lambda c: (
            w[0] * c["l_score"] - w[1] * c["r_score"] + w[2] * c["d_score"] + w[3] * c["c_score"],
            c["node_name"],
        ),
    )["node_name"]


FULL = (1.0, 1.0, 0.5, 1.0)
variants = {
    "no_load": (0.0, 1.0, 0.5, 1.0),
    "no_reliability": (1.0, 0.0, 0.5, 1.0),
    "no_latency": (1.0, 1.0, 0.0, 1.0),
    "no_speed": (1.0, 1.0, 0.5, 0.0),
    "no_load_no_speed": (0.0, 1.0, 0.5, 0.0),
    "speed_only": (0.0, 0.0, 0.0, 1.0),
}
full_choice = [choose(d["candidates"], FULL) for d in dec]
terms: dict[str, dict[str, float]] = {}
for d in dec:
    for c in d["candidates"]:
        terms.setdefault(c["node_name"], []).append(c)  # type: ignore[arg-type, union-attr]
numbers["decisions5"] = {
    "n": len(dec),
    "changed": {
        v: sum(choose(d["candidates"], w) != f for d, f in zip(dec, full_choice, strict=True))
        for v, w in variants.items()
    },
    "choices": {
        v: dict(Counter(choose(d["candidates"], w) for d in dec))
        for v, w in {"full": FULL, **variants}.items()
    },
    "terms": {
        n: {
            k: st.fmean(c[k] for c in cs)
            for k in (  # type: ignore[index, union-attr]
                "l_score",
                "r_score",
                "d_score",
                "c_score",
                "s_score",
                "raw_util",
                "raw_rtt_ewma_ms",
                "raw_samples_per_second",
                "weighted_success",
                "weighted_failure",
            )
        }
        for n, cs in sorted(terms.items())
    },
}

# --- Coordinator probes before and after its memory was doubled (23 Dec) ---------
probes = json.loads((REAL / "20261223-coordinator-probes.json").read_text(encoding="utf-8"))["runs"]


def _sec(v: str) -> int:
    h, m_, s_ = map(int, v.split(":"))
    return h * 3600 + m_ * 60 + s_


numbers["probes"] = {}
for vm in ("B1s", "B1ms"):
    rs = [r for r in probes if r["vm"] == vm]
    long, shared = 0, 0
    for r in rs:
        g10 = [
            (n, _sec(a), _sec(b))
            for n, gs in r["heartbeat_gaps_over_5s"].items()
            for a, b, w in gs
            if w > 10
        ]
        long += len(g10)
        shared += sum(any(m != n and a2 < b and b2 > a for m, a2, b2 in g10) for n, a, b in g10)
    numbers["probes"][vm] = {
        "runs": len(rs),
        "ok": sum(r["coordinator"]["ok"] for r in rs),  # type: ignore[index]
        "failed": sum(r["coordinator"]["failed"] for r in rs),
        "max_s": max(r["coordinator"]["max_s"] for r in rs),
        "over10": long,
        "over10_shared": shared,
    }
numbers["host"] = json.loads(
    (REAL / "20261223-coordinator-probes.json").read_text(encoding="utf-8")
)["host"]
numbers["freeze_run"] = next(
    {
        "max_s": r["coordinator"]["max_s"],
        "control_max_s": r["control"]["max_s"],
        "gaps": r["heartbeat_gaps_over_5s"],
    }
    for r in probes
    if r["what"].startswith("6 jobs")
)

# --- Heartbeat inter-arrival gaps and the detector trade-off -----------------
rows = list(csv.DictReader((REAL / "20261012-heartbeats.csv").open(encoding="utf-8")))
by_node: dict[str, list[float]] = {}
for r in rows:
    ts = datetime.fromisoformat(r["ts"].replace("+00", "+00:00")).timestamp()
    by_node.setdefault(r["node"], []).append(ts)
gaps: dict[str, list[float]] = {}
for node, stamps in by_node.items():
    stamps.sort()
    # A gap over 120 s is the machine leaving (lab session ended), not jitter.
    gaps[node] = [b - a for a, b in zip(stamps, stamps[1:], strict=False) if 0 < b - a < 120]
hours = sum(sum(g) for g in gaps.values()) / 3600
numbers["heartbeats"] = {
    "nodes": len(gaps),
    "intervals": sum(len(g) for g in gaps.values()),
    "node_hours": hours,
    "per_node": {
        n: {
            "p50": st.median(g),
            "p99": sorted(g)[int(0.99 * len(g))],
            "max": max(g),
            "over5": sum(x > 5 for x in g),
        }
        for n, g in sorted(gaps.items())
    },
}


def phi(elapsed: float, mean: float, std: float) -> float:
    p_later = 0.5 * math.erfc((elapsed - mean) / (std * math.sqrt(2)))
    return -math.log10(max(p_later, 1e-12))


def evaluate(
    pause: float, threshold: float = 3.0, floor: float = 3.0, window: int = 20, min_std: float = 0.5
) -> tuple[float, float]:
    """(false suspicions per node-hour, median detection time of a real crash),
    replaying the shipped φ-accrual detector over the real arrival times."""
    false, detect = 0, []
    for g in gaps.values():
        for i in range(window, len(g)):
            hist = g[i - window : i]
            mean = st.fmean(hist) + pause
            std = max(st.pstdev(hist), min_std)
            # Smallest silence at which this detector would declare failure.
            lo, hi = 0.0, 600.0
            for _ in range(40):
                mid = (lo + hi) / 2
                if phi(mid, mean, std) >= threshold:
                    hi = mid
                else:
                    lo = mid
            trigger = max(hi, floor)
            detect.append(trigger)
            if g[i] > trigger:
                false += 1  # the node was alive: the next heartbeat did arrive
    return false / hours, st.median(detect)


pauses = [0.0, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 10.0, 12.0, 15.0]
curve = [(p, *evaluate(p)) for p in pauses]
numbers["detector_curve"] = [
    {"pause_s": p, "false_per_node_hour": f, "median_detect_s": d} for p, f, d in curve
]
fig, ax = plt.subplots(figsize=(3.5, 2.3))
ax.plot([c[2] for c in curve], [c[1] for c in curve], "o-", color="#1f4e79", markersize=3)
for p, f, d in curve:
    if p in (0.0, 2.0, 8.0, 15.0):
        ax.annotate(f"{p:g} s", (d, f), textcoords="offset points", xytext=(4, 3), fontsize=6.5)
ax.set_xlabel("Median time to detect a crash (s)")
ax.set_ylabel("False suspicions / node-hour")
ax.spines[["top", "right"]].set_visible(False)
fig.tight_layout(pad=0.4)
fig.savefig(FIG / "fig_detector.png")
plt.close(fig)

# --- Trainer priority on CPU-only lab PCs: heartbeat gaps training vs idle -----
# Same machine, same day, training vs idle: server-side conditions (detector
# setting, server swap) are shared by both windows, so they cancel out.
windows_csv = REAL / "lab-lease-windows.csv"
if windows_csv.exists():
    windows: dict[str, list[tuple[float, float]]] = {}
    for r in csv.DictReader(windows_csv.open(encoding="utf-8")):

        def _t(v: str) -> float:
            return datetime.fromisoformat(v.replace("+00", "+00:00")).timestamp()

        windows.setdefault(r["node"], []).append((_t(r["granted_at"]), _t(r["released_at"])))
    stamps_all: dict[str, list[float]] = {}
    for f in sorted(REAL.glob("2026*-heartbeats.csv")):
        for r in csv.DictReader(f.open(encoding="utf-8")):
            if r["node"] in windows:
                stamps_all.setdefault(r["node"], []).append(
                    datetime.fromisoformat(r["ts"].replace("+00", "+00:00")).timestamp()
                )
    priority = {}
    for node, stamps in sorted(stamps_all.items()):
        stamps.sort()
        busy, idle = [], []
        for a, b in zip(stamps, stamps[1:], strict=False):
            if not 0 < b - a < 120:
                continue
            training = any(g <= a and b <= e for g, e in windows[node])
            (busy if training else idle).append(b - a)

        def _gap_stats(g: list[float]) -> dict[str, float | int | None]:
            return {
                "n": len(g),
                "p99": sorted(g)[int(0.99 * len(g))] if g else None,
                "max": max(g, default=None),
                "over5": sum(x > 5 for x in g),
            }

        priority[node] = {"training": _gap_stats(busy), "idle": _gap_stats(idle)}
    numbers["priority"] = priority

# --- Heartbeat gaps by network type ---------------------------------------------
# Network of each machine, from the fleet table in bench/report/real/README.md.
NETWORK = {
    "node-02": "hotspot",
    "node-03": "hotspot",
    "node-06": "campus LAN",
    "node-07": "campus LAN",
    "node-08": "campus LAN",
}
by_net: dict[str, list[float]] = {}
for node, g in gaps.items():
    by_net.setdefault(NETWORK[node], []).extend(g)
numbers["heartbeats_by_network"] = {
    net: {
        "intervals": len(g),
        "p50": st.median(g),
        "p99": sorted(g)[int(0.99 * len(g))],
        "over5": sum(x > 5 for x in g),
        "over10": sum(x > 10 for x in g),
        "node_hours": sum(g) / 3600,
    }
    for net, g in sorted(by_net.items())
}
# Silences over 10 s that overlap another machine's silence (shared cause).
long_gaps = [
    (n, a, b)
    for n, s in by_node.items()
    for a, b in zip(sorted(s), sorted(s)[1:], strict=False)
    if 10 < b - a < 120
]
numbers["heartbeats"]["over10"] = len(long_gaps)  # type: ignore[index]
numbers["heartbeats"]["over10_overlapping"] = sum(  # type: ignore[index]
    any(m != n and a2 < b and b2 > a for m, a2, b2 in long_gaps) for n, a, b in long_gaps
)

# Is that overlap more than chance? Jitter each machine's silences by one random
# offset of up to ten minutes, which keeps sessions and per-machine burstiness,
# and count again.
import random  # noqa: E402
from bisect import bisect_right  # noqa: E402

_rng, _null = random.Random(1), []
for _ in range(2000):
    off = {n: _rng.uniform(-600, 600) for n in by_node}
    sh = [(n, a + off[n], b + off[n]) for n, a, b in long_gaps]
    _null.append(sum(any(m != n and a2 < b and b2 > a for m, a2, b2 in sh) for n, a, b in sh))
numbers["heartbeats"]["overlap_null_mean"] = st.fmean(_null)  # type: ignore[index]
numbers["heartbeats"]["overlap_null_max"] = max(_null)  # type: ignore[index]
numbers["heartbeats"]["overlap_null_p"] = (
    1
    + sum(
        x >= numbers["heartbeats"]["over10_overlapping"]  # type: ignore[index]
        for x in _null
    )
) / (1 + len(_null))


def fleet_aware(
    pause: float,
    quiet: float,
    cap: float = math.inf,
    threshold: float = 3.0,
    floor: float = 3.0,
    window: int = 20,
    min_std: float = 0.5,
) -> dict[str, float]:
    """Replay a detector that holds a suspicion while another machine is silent too.

    Causal: at the instant the detector would fire, only arrivals up to that
    instant are used. A suspicion is held while any other machine that is present
    (heard within 120 s) has been silent for more than `quiet` seconds, and is
    raised as soon as none is, or after `cap` seconds. `quiet` = inf gives the
    plain detector. Without a cap, two machines that crash together would hold
    each other's suspicion for ever.
    """

    def other_silent_until(node: str, t: float) -> float | None:
        """If another machine is silent at t, when that silence ends."""
        ends = []
        for m, s in by_node.items():
            k = bisect_right(s, t)
            if m == node or k == 0 or k == len(s):
                continue
            if quiet < t - s[k - 1] and s[k] - s[k - 1] < 120:
                ends.append(s[k])
        return max(ends) if ends else None

    false, detect, held = 0, [], 0
    for n, s in by_node.items():
        iv = [(a, b) for a, b in zip(s, s[1:], strict=False) if 0 < b - a < 120]
        for i in range(window, len(iv)):
            hist = [y - x for x, y in iv[i - window : i]]
            mean, std = st.fmean(hist) + pause, max(st.pstdev(hist), min_std)
            t = iv[i][0] + max(mean + Z3 * std, floor)
            first = t
            while (e := other_silent_until(n, t)) is not None:
                t = min(e + 1e-6, first + cap)
                if t >= first + cap:
                    break
            held += t > first
            detect.append(t - iv[i][0])
            false += iv[i][1] > t
    return {
        "false_per_node_hour": false / hours,
        "false": false,
        "median_detect_s": st.median(detect),
        "p99_detect_s": sorted(detect)[int(0.99 * len(detect))],
        "held_share": held / len(detect),
    }


# phi >= 3 is the same as a silence of mean + 3.09 sd (the 0.999 normal quantile).
from scipy.stats import norm  # noqa: E402

Z3 = float(norm.ppf(1 - 10**-3.0))
QUIET_S = 3.0  # the detector's own silence floor, not tuned
HOLD_CAP_S = 10.0  # the detector's existing bootstrap silence threshold, not tuned
numbers["fleet_aware_caps"] = {
    f"{c:g}": {f"{p:g}": fleet_aware(p, QUIET_S, c) for p in (2.0, 8.0)} for c in (5.0, 10.0, 20.0)
}
numbers["plain_long_pause"] = {f"{p:g}": fleet_aware(p, math.inf) for p in (10.0, 12.0, 15.0)}
numbers["fleet_aware"] = {
    f"{p:g}": {
        "plain": fleet_aware(p, math.inf),
        "aware": fleet_aware(p, QUIET_S, HOLD_CAP_S),
        "uncapped": fleet_aware(p, QUIET_S),
    }
    for p in (0.0, 1.0, 2.0, 3.0, 4.0, 6.0, 8.0, 10.0)
}

# --- Controlled single-host experiments (bench/report/*.json) -------------------
# One laptop, several real agents; each artifact records which claims it could
# not test. Only fields the artifacts contain are copied here.
BENCH = ROOT / "bench" / "report"


def _artifact(name: str) -> dict:
    d = json.loads((BENCH / name).read_text(encoding="utf-8"))
    return d.get("results", d)


rel = _artifact("20260728T155702-reliability_placement.json")["placement_by_scheduler"]
rel_before = _artifact("20260728T154205-reliability_placement.json")["placement_by_scheduler"]
lat = _artifact("20261002T192259-latency_placement.json")
rec1 = _artifact("20261002T200914-failure_recovery.json")
scal = _artifact("20261002T191552-scalability.json")["by_fleet_size"]
gpu_runs = (
    _artifact("20261002T175843-gpu_utilization.json")["runs"]
    + _artifact("20261002T182653-gpu_utilization_custom.json")["runs"]
)
sync = _artifact("20261004T154118-sync_overhead.json")
numbers["controlled"] = {
    "reliability_placement": {
        s: {"trials": v["trials"], "on_better": v["placed_on_healthy"]} for s, v in rel.items()
    },
    "reliability_placement_before_fix": {
        s: {"trials": v["trials"], "on_better": v["placed_on_healthy"]}
        for s, v in rel_before.items()
    },
    "latency_placement": {
        s: {"trials": v["trials"], "on_better": v["placed_on_near"]}
        for s, v in lat["placement_by_scheduler"].items()
    },
    "latency_rtt_ms": lat["rtt_ewma_ms_after_settling"],
    "latency_injected_ms": lat["injected_delay_ms"],
    "recovery_single_host": {
        "detect_s": rec1["stages"]["detection_seconds"],
        "restarted_s": rec1["stages"]["training_restarted_seconds"],
        "resumed_s": rec1["stages"]["checkpoint_resume_seconds"],
        "resumed_from_step": rec1["stages"]["resumed_from_step"],
        "final_test_accuracy": rec1["final_test_accuracy"],
    },
    "scalability": [
        {
            "agents": r["agents"],
            "submit_to_scheduled_ms": r["submit_to_scheduled_ms"]["median"],
            "scheduler_pass_ms": r["background_passes"]["scheduler_pass"]["mean_ms"],
            "detector_pass_ms": r["background_passes"]["failure_detector_pass"]["mean_ms"],
            "cpu_percent": r["orchestrator_cpu_percent_mean"],
            "memory_mib": r["orchestrator_memory_mib_max"],
            "false_declarations": r["nodes_falsely_declared_dead"],
        }
        for r in scal
    ],
    "gpu_utilization": [
        {
            "label": r["label"],
            "training_mean": r["training_phase"]["mean_percent"],
            "training_p10": r["training_phase"]["p10_percent"],
            "whole_run_mean": r["whole_run"]["mean_percent"],
            "accuracy": r.get("final_test_accuracy"),
        }
        for r in gpu_runs
    ],
    "sync_overhead": {
        "with_sync_s": sync["measured"]["step_seconds_with_sync"],
        "without_sync_s": sync["measured"]["step_seconds_without_sync"],
        "share": sync["measured"]["sync_share_of_step"],
        "topology": sync["topology"],
    },
}

(OUT / "numbers.json").write_text(json.dumps(numbers, indent=1, default=float), encoding="utf-8")
print(json.dumps(numbers, indent=1, default=float)[:6000])
