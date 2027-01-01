# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""Independent recalculation of the manuscript's numbers from the raw files.

Shares no code with docs/paper/analysis.py. Reads raw results only; writes
revision/results/recomputed.json.
"""

import csv
import glob
import json
import math
import random
import statistics as st
from datetime import datetime
from itertools import product
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REAL = ROOT / "bench/report/real"
def load(g):
    return json.loads(Path(glob.glob(str(REAL / g))[0]).read_text(encoding="utf-8"))
out = {}


# exact Mann-Whitney by enumeration (two-sample, no ties expected), one-sided "a smaller"
def mwu_less(a, b):
    u = sum((x > y) + 0.5 * (x == y) for x in a for y in b)
    pool = sorted(a + b)
    {v: i for i, v in enumerate(pool)}
    n, m = len(a), len(b)
    N = n + m
    # distribution of rank sums by dynamic programming
    dp = [dict() for _ in range(n + 1)]
    dp[0][0] = 1
    for r in range(N):
        for k in range(min(r + 1, n), 0, -1):
            for s, c in list(dp[k - 1].items()):
                dp[k][s + r] = dp[k].get(s + r, 0) + c
    tot = math.comb(N, n)
    base = n * (n - 1) / 2
    return sum(c for s, c in dp[n].items() if s - base <= u) / tot


def signed_rank_less(d):  # exact, one-sided: d = a-b tends negative
    r = {v: i + 1 for i, v in enumerate(sorted(abs(x) for x in d))}
    w = sum(r[abs(x)] for x in d if x > 0)
    n = len(d)
    return sum(sum(i + 1 for i in range(n) if s[i]) <= w for s in product((0, 1), repeat=n)) / 2**n


def ms(v):
    return {
        "n": len(v),
        "mean": st.fmean(v),
        "sd": st.stdev(v),
        "median": st.median(v),
        "min": min(v),
        "max": max(v),
    }


for key, pat in (("P2", "*placement2gpu-cpu.json"), ("P5", "*placement-lab5.json")):
    jobs = load(pat)["jobs"]
    by = {}
    for j in jobs:
        by.setdefault(j["scheduler"], []).append(j)
    full = [j["jct_s"] for j in by["adaptive"]]
    out[key] = {
        s: {
            **ms([j["jct_s"] for j in js]),
            "p_less": None if s == "adaptive" else mwu_less(full, [j["jct_s"] for j in js]),
            "nodes": {
                n: sum(j["nodes"][-1] == n for j in js)
                for n in sorted({j["nodes"][-1] for j in js})
            },
        }
        for s, js in by.items()
    }
    nodes = {}
    for j in jobs:
        nodes.setdefault(j["nodes"][-1], []).append(j["jct_s"])
    out[key + "_machines"] = {n: ms(v) for n, v in sorted(nodes.items())}

# deferral pairs
a = [load(f"*scaling-mctlab-adaptive-r{r}.json") for r in range(1, 6)]
g = [load(f"*scaling-mctlab-adaptive_no_defer-r{r}.json") for r in range(1, 6)]
def span(d):
    return max(j["finished"] for j in d["jobs"]) - min(j["submitted"] for j in d["jobs"])
A, G = [span(d) for d in a], [span(d) for d in g]
D = [x - y for x, y in zip(A, G, strict=False)]
out["deferral"] = {
    "hold": ms(A),
    "greedy": ms(G),
    "diff": ms([-d for d in D]),
    "p_one": signed_rank_less(D),
    "p_two": min(1, 2 * signed_rank_less(D)),
    "reduction": 1 - sum(A) / sum(G),
    "stored_makespan_agrees": max(
        abs(x - d["makespan_s"]) for x, d in zip(A + G, a + g, strict=False)
    ),
    "lost_attempts": sum(j["attempts"] - 1 for d in a + g for j in d["jobs"]),
    "jobs": sum(len(d["jobs"]) for d in a + g),
    "reduction_pairs_2_5": 1 - sum(A[1:]) / sum(G[1:]),
}

# recovery
T = [
    t
    for f in glob.glob(str(REAL / "*recovery-*.json"))
    for t in json.loads(Path(f).read_text(encoding="utf-8"))["trials"]
]
K, C = load("*crash-kill.json")["trials"], load("*crash-cut.json")["trials"]
for name, ts in (("oct", T), ("kill", K), ("cut", C)):
    out["rec_" + name] = {k: ms([t[k] for t in ts]) for k in ("detect_s", "restart_s", "resumed_s")}
    out["rec_" + name]["by_detector"] = sum("suspicion" in t["detail"] for t in ts)
    out["rec_" + name]["resumed"] = sum((t["resumed_from_step"] or 0) > 0 for t in ts)
    if name != "oct":
        lost = [t["est_step_at_fault"] - t["resumed_from_step"] for t in ts]
        out["rec_" + name]["lost"] = {**ms(lost), "share": st.fmean(lost) / 3128}
n = len(T) + len(K) + len(C)
z = 1.96
out["rec_all"] = {
    "n": n,
    "wilson95_lower": (1 + z * z / (2 * n) - z * math.sqrt(z * z / (4 * n * n))) / (1 + z * z / n),
    "cp95_two_sided_lower": 0.025 ** (1 / n),
}

# heartbeats
S = {}
for r in csv.DictReader((REAL / "20261012-heartbeats.csv").open(encoding="utf-8")):
    S.setdefault(r["node"], []).append(
        datetime.fromisoformat(r["ts"].replace("+00", "+00:00")).timestamp()
    )
for s in S.values():
    s.sort()
gaps = {
    m: [(x, y) for x, y in zip(s, s[1:], strict=False) if 0 < y - x < 120] for m, s in S.items()
}
hours = sum(y - x for v in gaps.values() for x, y in v) / 3600
L = [(m, x, y) for m, v in gaps.items() for x, y in v if y - x > 10]
def ov(L):
    return sum(any(m != p and q < y and w > x for p, q, w in L) for m, x, y in L)
rng = random.Random(20270101)
null = []
for _ in range(2000):
    o = {m: rng.uniform(-600, 600) for m in S}
    null.append(ov([(m, x + o[m], y + o[m]) for m, x, y in L]))
out["hb"] = {
    "intervals": sum(map(len, gaps.values())),
    "node_hours": hours,
    "long": len(L),
    "shared": ov(L),
    "null_mean": st.fmean(null),
    "null_max": max(null),
    "p": (1 + sum(x >= ov(L) for x in null)) / 2001,
    "excluded_over_120s": sum(
        y - x >= 120 for s in S.values() for x, y in zip(s, s[1:], strict=False)
    ),
}
def wl(s, f):
    return (lambda n, p: (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n))(s + f, s / (s + f))
out["wilson"] = {"prior": wl(1, 1), "after20": wl(21, 1)}
(ROOT / "revision/results/recomputed.json").write_text(json.dumps(out, indent=1))


def show(o, p=""):
    for k, v in o.items():
        if isinstance(v, dict):
            show(v, p + k + ".")
        else:
            print(p + k, round(v, 4) if isinstance(v, float) else v)


show(out)
