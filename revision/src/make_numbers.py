# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""numbers.json for the revision: the original file plus the new-validation results."""

import json
from pathlib import Path

H = Path(__file__).resolve().parent
R = H.parent / "results"
N = json.loads((H.parents[1] / "docs/paper/numbers.json").read_text(encoding="utf-8"))
def load(n):
    return json.loads((R / n).read_text(encoding="utf-8"))
def conv(r):
    return {"false": r["false"], "false_per_node_hour": r["per_hour"], "median_detect_s": r["median"], "mean_detect_s": r["mean"], "p99_detect_s": r["p99"], "held_share": r["held"]}
for k, v in load("detector_curve.json").items():
    assert (
        v["plain"]["false"] == N["fleet_aware"][k]["plain"]["false"]
    )  # same plain replay as before
    N["fleet_aware"][k] = {m: conv(x) for m, x in v.items()}
D = load("detector_replay.json")
N["fleet_aware_caps"] = {
    c: {p: conv(D[f"pause_{p}"][f"causal_cap{c}"]) for p in ("2", "8")} for c in ("5", "20")
}
N["replay_checks"] = {
    "placebo": {p: D[f"pause_{p}"]["placebo"] for p in ("2", "8")},
    "halves": {
        p: {h: D[f"pause_{p}"][h] for h in ("first_half", "second_half")} for p in ("2", "8")
    },
    "equal_false": D["equal_false_plain_pause"],
}
N["mct5"] = load("mct_baseline.json")
# exact (not normal-approximation) one-sided Mann-Whitney p-values, Holm over six comparisons
X = {k: v["p_less"] for k, v in load("recomputed.json")["P2"].items() if v["p_less"] is not None}
run = 0.0
for i, k in enumerate(sorted(X, key=X.get)):
    run = max(run, min(1.0, (len(X) - i) * X[k]))
    N["placement"][k]["p_vs_adaptive"], N["placement"][k]["p_holm"] = X[k], run
(H / "numbers.json").write_text(json.dumps(N, indent=1), encoding="utf-8")
