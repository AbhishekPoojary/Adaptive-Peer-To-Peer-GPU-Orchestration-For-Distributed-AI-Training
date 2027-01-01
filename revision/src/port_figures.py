# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""Derive figures.py from docs/paper/figures_jgc.py: Arial, 600 dpi, vector copies, causal replay, MCT panel."""

from pathlib import Path

H = Path(__file__).resolve().parent
s = (H.parents[1] / "docs/paper/figures_jgc.py").read_text(encoding="utf-8")


def r(a, b, n=1):
    global s
    assert s.count(a) >= 1, a
    s = s.replace(a, b) if n == 0 else s.replace(a, b, n)


r(
    '"font.family": "serif",',
    '"font.family": "sans-serif", "svg.fonttype": "none", "pdf.fonttype": 42,',
)
r('"font.serif": ["Times New Roman"],', '"font.sans-serif": ["Arial"],')
r(
    '"mathtext.fontset": "stix"',
    '"mathtext.fontset": "custom", "mathtext.it": "Arial:italic", "mathtext.rm": "Arial"',
)
r('"savefig.dpi": 300', '"savefig.dpi": 600')
r("figsize=(3.9, ", "figsize=(3.5, ", 0)
a = s.index("# ---- Deferral at other queue lengths")
tail = s[a:]
s = s[:a]
tail = tail.replace(
    'ax.legend(loc="upper left", fontsize=8)',
    'ax.legend(loc="lower right", fontsize=7.5, labelspacing=.25)',
)
tail = tail.replace(
    "fig, ax = plt.subplots(figsize=(3.5, 2.7))",
    "fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.85, 2.35))",
)
b = tail.index('fig.savefig(FIG / "fig_jgc_queuesim.png")')
tail = (
    tail[:b]
    + """ax.set_title("(a) three machines, paired runs", fontsize=9)
q5 = NUM["mct5"]["queues"]; x5 = [int(k) for k in q5]
bx.plot(x5, [v["score_greedy"]["makespan"] for v in q5.values()], color=ACC2, lw=1.2, label="score, no deferral")
bx.plot(x5, [v["deployed"]["makespan"] for v in q5.values()], color=ACC, lw=1.4, label="score with deferral (deployed)")
bx.plot(x5, [v["mct"]["makespan"] for v in q5.values()], color=INK, lw=1.2, ls="--", label="plain MCT")
bx.set_xlabel("Jobs in the queue"); bx.set_ylabel("Makespan (s)"); bx.set_xlim(0, 41); bx.set_ylim(0, None)
bx.legend(loc="upper left", fontsize=8); bx.yaxis.grid(True); bx.set_axisbelow(True)
bx.set_title("(b) five machines, shipped scheduler code", fontsize=9)
fig.tight_layout(w_pad=2.0)
"""
    + tail[b:]
)
s += tail
s = s.replace(
    "plt.rcParams.update(\n",
    """_save = matplotlib.figure.Figure.savefig
def _all(self, path, **k):
    _save(self, path, **k)
    for e in (".pdf", ".svg"): _save(self, Path(path).parents[2] / "figures" / (Path(path).stem + e), **k)
import matplotlib.figure  # noqa: E402
matplotlib.figure.Figure.savefig = _all
plt.rcParams.update(
""",
    1,
).replace(
    "_save = matplotlib.figure.Figure.savefig",
    "import matplotlib.figure\n_save = matplotlib.figure.Figure.savefig",
    1,
)
for a, b in (
    ("Orchestrator", "Coordinator"),
    ("Reliable vs failing node", "Reliable vs failing agent"),
    ("Near vs +100 ms node", "Near vs +100 ms agent"),
    ("on the better node", "on the better agent"),
    ("vs +100 ms node", "vs +100 ms agent"),
):
    s = s.replace(a, b)
import re

for fig, w in (
    ("jct", 2.75),
    ("place5", 2.75),
    ("recovery", 2.85),
    ("tradeoff", 3.2),
):  # so that lettering is about 8 pt in one column
    e = s.index(f'fig.savefig(FIG / "fig_jgc_{fig}.png")')
    i = s.rindex("figsize=(", 0, e)
    s = s[:i] + re.sub(r"figsize=\([\d.]+", f"figsize=({w}", s[i:e], count=1) + s[e:]
(H / "figures.py").write_text("# ruff: noqa: E402\n" + s, encoding="utf-8")
