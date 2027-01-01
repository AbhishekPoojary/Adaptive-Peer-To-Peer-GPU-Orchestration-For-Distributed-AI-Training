# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""NEW VALIDATION: causal fleet-aware replay at every pause drawn in the trade-off figure."""

import contextlib
import io
import json
import runpy
from pathlib import Path

here = Path(__file__).resolve().parent
with contextlib.redirect_stdout(io.StringIO()):
    g = runpy.run_path(str(here / "detector_replay.py"))
rep = g["replay"]
N = json.loads((here.parents[1] / "docs/paper/numbers.json").read_text(encoding="utf-8"))
out = {str(k): {"plain": rep(float(k), "plain"), "aware": rep(float(k))} for k in N["fleet_aware"]}
(here.parent / "results/detector_curve.json").write_text(json.dumps(out, indent=1))
for k, v in out.items():
    print(
        k,
        {m: {a: round(b, 3) for a, b in x.items()} for m, x in v.items()},
        "| old aware",
        N["fleet_aware"][k]["aware"]["false"],
    )
