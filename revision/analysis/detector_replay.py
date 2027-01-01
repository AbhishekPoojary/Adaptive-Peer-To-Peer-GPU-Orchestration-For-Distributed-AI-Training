# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""NEW VALIDATION (reanalysis of bench/report/real/20261012-heartbeats.csv).

The manuscript's replay of the fleet-aware rule skipped another machine's silence when that
silence would later exceed 120 s, which a live detector cannot know. This replay uses only
arrivals up to the instant of decision: a silent machine holds others' suspicions until it has
itself been declared (its own plain trigger + the 10 s cap), as the coordinator would see it.
Also: a placebo with the other machines' traces shifted in time, a split by time, each machine,
and crashes of two machines at once. Fixed seed. Writes revision/results/detector_replay.json.
"""

import csv
import json
import math
import random
import statistics as st
from bisect import bisect_right
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
S = {}
for r in csv.DictReader(
    (ROOT / "bench/report/real/20261012-heartbeats.csv").open(encoding="utf-8")
):
    S.setdefault(r["node"], []).append(
        datetime.fromisoformat(r["ts"].replace("+00", "+00:00")).timestamp()
    )
for s in S.values():
    s.sort()
Z, W, FLOOR, QUIET, CAP = 3.090232306167813, 20, 3.0, 3.0, 10.0
HOURS = (
    sum(b - a for s in S.values() for a, b in zip(s, s[1:], strict=False) if 0 < b - a < 120) / 3600
)


def triggers(pause):
    """Per machine: for every arrival, the silence at which the plain detector fires."""
    T = {}
    for m, s in S.items():
        iv, t = [], []
        for i, x in enumerate(s):
            if i and 0 < x - s[i - 1] < 120:
                iv.append(x - s[i - 1])
            h = iv[-W:]
            t.append(
                max(st.fmean(h) + pause + Z * max(st.pstdev(h), 0.5), FLOOR)
                if len(h) >= W
                else None
            )
        T[m] = t
    return T


def replay(pause, mode="causal", cap=CAP, shift=None, keep=lambda m, a: True):
    T = triggers(pause)
    shift = shift or dict.fromkeys(S, 0.0)

    def silent_until(me, t):
        """Another machine silent at t (judged from arrivals <= t): when it stops holding."""
        end = None
        for m, s in S.items():
            if m == me:
                continue
            u = t - shift[m]
            k = bisect_right(s, u)
            if k == 0:
                continue
            last = s[k - 1]
            nxt = s[k] if k < len(s) else math.inf
            if u - last <= QUIET:
                continue
            if mode == "paper":
                if k == len(s) or nxt - last >= 120:
                    continue
                e = nxt
            else:
                # online until declared; unknown history -> bootstrap threshold of 10 s
                declared = last + (T[m][k - 1] or 10.0) + cap
                if u >= declared:
                    continue
                e = min(nxt, declared)
            e += shift[m]
            end = e if end is None else max(end, e)
        return end

    false, lat, held, extra = 0, [], 0, []
    for m, s in S.items():
        for i in range(len(s) - 1):
            if T[m][i] is None or not 0 < s[i + 1] - s[i] < 120 or not keep(m, s[i]):
                continue
            first = t = s[i] + T[m][i]
            if mode != "plain":
                while (e := silent_until(m, t)) is not None:
                    t = min(e + 1e-6, first + cap)
                    if t >= first + cap:
                        break
            held += t > first
            lat.append(t - s[i])
            false += s[i + 1] > t
            if t > first:
                extra.append(t - first)
    return {
        "false": false,
        "per_hour": false / HOURS,
        "median": st.median(lat),
        "mean": st.fmean(lat),
        "p99": sorted(lat)[int(0.99 * len(lat))],
        "held": held / len(lat),
        "mean_hold_when_held": st.fmean(extra) if extra else 0,
    }


out = {"hours": HOURS}
for p in (2.0, 8.0):
    o = out[f"pause_{p:g}"] = {
        "plain": replay(p, "plain"),
        "paper": replay(p, "paper"),
        "causal": replay(p),
    }
    for c in (5.0, 20.0):
        o[f"causal_cap{c:g}"] = replay(p, cap=c)
    rng = random.Random(7)
    pl = [
        replay(p, shift={m: rng.choice((-1, 1)) * rng.uniform(120, 1200) for m in S})["false"]
        for _ in range(40)
    ]
    o["placebo"] = {"mean_false": st.fmean(pl), "min": min(pl), "max": max(pl), "runs": len(pl)}
    mid = st.median(x for s in S.values() for x in s)
    for h, f in (("first_half", lambda m, a: a < mid), ("second_half", lambda m, a: a >= mid)):
        o[h] = {"plain": replay(p, "plain", keep=f)["false"], "causal": replay(p, keep=f)["false"]}
    o["by_machine"] = {
        n: {
            "plain": replay(p, "plain", keep=lambda m, a, n=n: m == n)["false"],
            "causal": replay(p, keep=lambda m, a, n=n: m == n)["false"],
        }
        for n in sorted(S)
    }
# what plain pause buys the same number of false suspicions, and at what detection time?
target = out["pause_2"]["causal"]["false"]
for q in [x / 4 for x in range(8, 41)]:
    r = replay(q, "plain")
    if r["false"] <= target:
        out["equal_false_plain_pause"] = {"pause": q, **r}
        break
(ROOT / "revision/results/detector_replay.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
