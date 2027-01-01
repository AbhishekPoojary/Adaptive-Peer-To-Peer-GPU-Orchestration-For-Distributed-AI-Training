"""Checkpoint uploads per lease, from the coordinator's log of the 30 Dec crash tests.

The log holds the network addresses of the authors' machines, so it stays private;
this keeps only counts per lease. Usage: python upload_log.py LOG OUT.json
"""

from __future__ import annotations

import json
import re
import sys
from collections import defaultdict
from pathlib import Path

PRACTICE_JOB = "3fb6224f"  # the practice round, not part of the results

lines = Path(sys.argv[1]).read_text(encoding="utf-8-sig", errors="replace").splitlines()
job: dict[str, str] = {}
attempt: dict[str, int] = {}
first: dict[str, int] = {}
puts: dict[str, list[tuple[int, int]]] = defaultdict(list)
errors = 0
for i, line in enumerate(lines):
    errors += line.strip() == "starlette.requests.ClientDisconnect"
    if m := re.search(r"/leases/([0-9a-f-]{36})/stream\?epoch=(\d+)", line):
        attempt[m[1]] = int(m[2])
    m = re.search(
        r'"(\w+) /leases/([0-9a-f-]{36})/checkpoint-objects/\w+/([0-9a-f-]{36})\S* HTTP/\S+ (\d+)',
        line,
    )
    if m:
        job[m[2]] = m[3]
        first.setdefault(m[2], i)
        if m[1] == "PUT":
            puts[m[2]].append((i, int(m[4])))

by_job: dict[str, list[str]] = defaultdict(list)
for lease in job:
    by_job[job[lease]].append(lease)
rows = []
for j, leases in by_job.items():
    # A job here has at most two attempts; one that never opened a stream is the other one.
    assert len(leases) <= 2
    for lease in leases:
        if lease not in attempt:
            others = [attempt[x] for x in leases if x in attempt]
            attempt[lease] = 3 - others[0] if others else 1
    for lease in leases:
        later = [first[x] for x in leases if attempt[x] > attempt[lease]]
        refused = [i for i, s in puts[lease] if s == 409]
        ok = [i for i, s in puts[lease] if s < 300]
        rows.append({
            "job": j, "lease": lease, "attempt": attempt[lease],
            "practice": j.startswith(PRACTICE_JOB), "replaced": bool(later),
            "accepted": len(ok), "refused": len(refused),
            "accepted_after_first_refusal": sum(bool(refused) and i > refused[0] for i in ok),
            "accepted_after_next_attempt_began": sum(bool(later) and i > min(later) for i in ok),
        })
assert sum(r["accepted"] + r["refused"] for r in rows) == sum(map(len, puts.values()))
Path(sys.argv[2]).write_text(
    json.dumps({"uploads_cut_by_client": errors, "leases": rows}, indent=1) + "\n",
    encoding="utf-8",
)
