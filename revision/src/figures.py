# ruff: noqa: E402
"""Figures for the Journal of Grid Computing manuscript, drawn from raw results.

    python docs/paper/figures_jgc.py

Reads bench/report/real/*.json, bench/report/real/20261012-heartbeats.csv and
bench/report/*.json directly; nothing is typed in. Writes docs/paper/figures/fig_jgc_*.png.
"""

import collections
import csv
import json
import math
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402
from scipy.stats import t as tdist  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
FIG = Path(__file__).resolve().parent / "figures"
FIG.mkdir(exist_ok=True)

import matplotlib.figure

_save = matplotlib.figure.Figure.savefig


def _all(self, path, **k):
    _save(self, path, **k)
    for e in (".pdf", ".svg"):
        _save(self, Path(path).parents[2] / "figures" / (Path(path).stem + e), **k)


import matplotlib.figure  # noqa: E402

matplotlib.figure.Figure.savefig = _all
plt.rcParams.update(
    {
        "font.family": "sans-serif",
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "font.sans-serif": ["Arial"],
        "mathtext.fontset": "custom",
        "mathtext.it": "Arial:italic",
        "mathtext.rm": "Arial",
        "font.size": 9.5,
        "axes.labelsize": 10,
        "axes.titlesize": 10,
        "legend.fontsize": 8.5,
        "xtick.labelsize": 9,
        "ytick.labelsize": 9,
        "axes.linewidth": 0.7,
        "xtick.major.width": 0.7,
        "ytick.major.width": 0.7,
        "xtick.major.size": 3,
        "ytick.major.size": 3,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "legend.frameon": False,
        "savefig.dpi": 600,
        "savefig.bbox": "tight",
        "savefig.pad_inches": 0.03,
        "lines.linewidth": 1.2,
        "axes.grid": False,
        "grid.color": "#d9d9d9",
        "grid.linewidth": 0.5,
    }
)
INK = "#1a1a1a"
ACC = "#1f4e79"
ACC2 = "#b85c1e"
G1 = "#595959"
G2 = "#8c8c8c"
G3 = "#bfbfbf"
G4 = "#ececec"


plt.rcParams.update({"font.size": 8.5})
LW = 0.8


def canvas(w, h):
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


def box(
    ax,
    x,
    y,
    w,
    h,
    text="",
    fc="white",
    ec=INK,
    lw=LW,
    fs=8.5,
    bold=False,
    ls="-",
    r=0.04,
    ha="center",
    va="center",
    tc=INK,
    z=2,
    italic=False,
):
    p = FancyBboxPatch(
        (x, y),
        w,
        h,
        boxstyle=f"round,pad=0,rounding_size={r}",
        fc=fc,
        ec=ec,
        lw=lw,
        ls=ls,
        zorder=z,
    )
    ax.add_patch(p)
    if text:
        tx = x + w / 2 if ha == "center" else x + 0.08
        ty = y + h / 2 if va == "center" else y + h - 0.08
        ax.text(
            tx,
            ty,
            text,
            ha=ha,
            va=va,
            fontsize=fs,
            color=tc,
            zorder=z + 1,
            fontweight="bold" if bold else "normal",
            style="italic" if italic else "normal",
            linespacing=1.25,
        )
    return p


def arrow(
    ax, p, q, ls="-", color=INK, lw=LW, style="-|>", ms=7, conn="arc3", z=5, shrink_a=0, shrink_b=0
):
    a = FancyArrowPatch(
        p,
        q,
        arrowstyle=style,
        mutation_scale=ms,
        color=color,
        lw=lw,
        ls=ls,
        connectionstyle=conn,
        zorder=z,
        shrinkA=shrink_a,
        shrinkB=shrink_b,
    )
    ax.add_patch(a)
    return a


def label(
    ax,
    x,
    y,
    t,
    fs=7.5,
    color=G1,
    ha="center",
    va="center",
    rot=0,
    italic=True,
    bg=False,
    bold=False,
):
    kw = dict(bbox=dict(fc="white", ec="none", pad=0.6)) if bg else {}
    ax.text(
        x,
        y,
        t,
        fontsize=fs,
        color=color,
        ha=ha,
        va=va,
        rotation=rot,
        style="italic" if italic else "normal",
        fontweight="bold" if bold else "normal",
        zorder=6,
        **kw,
    )


# # Fig 3.1 System architecture
# =============================================================================
fig, ax = canvas(6.4, 4.45)
# users
box(ax, 0.05, 2.25, 1.35, 1.55, "", fc=G4, ec=G2, lw=0.6)
label(ax, 0.72, 3.65, "USERS", fs=7.5, italic=False, bold=True, color=G1)
box(
    ax,
    0.15,
    2.4,
    1.15,
    1.1,
    "Web browser\n(React dashboard)\n\nupload dataset\nsubmit job\n"
    "watch logs, metrics\ndownload model",
    fs=7.3,
)
box(ax, 0.05, 0.6, 1.35, 1.25, "", fc=G4, ec=G2, lw=0.6)
label(ax, 0.72, 1.7, "ADMINISTRATOR", fs=7.5, italic=False, bold=True, color=G1)
box(ax, 0.15, 0.72, 1.15, 0.85, "People page\nmint join tokens\nremove machines", fs=7.3)

# control plane
box(ax, 1.75, 0.25, 2.85, 3.75, "", fc="#f4f6f9", ec=ACC, lw=0.9)
label(
    ax,
    3.175,
    3.86,
    "CONTROL PLANE  —  one small cloud VM",
    fs=7.5,
    italic=False,
    bold=True,
    color=ACC,
)
box(ax, 1.9, 3.35, 2.55, 0.35, "Caddy reverse proxy — automatic HTTPS", fs=7.4)
box(ax, 1.9, 1.35, 2.55, 1.85, "", fc="white", ec=INK)
label(
    ax,
    3.175,
    3.06,
    "Coordinator  (FastAPI, async SQLAlchemy)",
    fs=7.8,
    italic=False,
    bold=True,
    color=INK,
)
comps = [
    ("REST + WebSocket API\nusers: scrypt + JWT\nmachines: Ed25519 + JWT", 1.98, 2.25),
    (
        "Adaptive scheduler\n$S_i=\\alpha L_i-\\beta R_i+\\gamma D_i+\\delta C_i$\n"
        "+ min. completion time",
        3.2,
        2.25,
    ),
    ("Lease manager\nepoch fencing, TTL sweep\nbounded retries", 1.98, 1.45),
    ("$\\varphi$-accrual failure\ndetector (0.5 s pass)\n→ reassign job", 3.2, 1.45),
]
for t, x, y in comps:
    box(ax, x, y, 1.17, 0.72, t, fs=6.9, fc="white", ec=G2, lw=0.6)
box(
    ax,
    1.9,
    0.4,
    1.2,
    0.75,
    "PostgreSQL 16\nnodes, jobs, leases,\ntelemetry, audit trail",
    fs=7.0,
    fc=G4,
)
box(
    ax,
    3.25,
    0.4,
    1.2,
    0.75,
    "MinIO object store\ndatasets, checkpoints\n(never exposed)",
    fs=7.0,
    fc=G4,
)
arrow(ax, (2.5, 1.35), (2.5, 1.15), style="<|-|>", ms=6)
arrow(ax, (3.85, 1.35), (3.85, 1.15), style="<|-|>", ms=6)
arrow(ax, (3.175, 3.35), (3.175, 3.2), style="<|-|>", ms=6)

# volunteers
box(ax, 4.95, 0.25, 1.4, 3.75, "", fc=G4, ec=G2, lw=0.6)
label(ax, 5.65, 3.86, "VOLUNTEER PEERS", fs=7.5, italic=False, bold=True, color=G1)
peers = [
    (
        "Peer A — GPU laptop",
        "agent + trainer in\nlocked-down container",
        "behind phone hotspot (NAT)",
        2.75,
    ),
    ("Peer B — CPU-only", "agent + trainer in\ncontainer", "behind campus LAN", 1.55),
    ("Peer C — no Docker", "agent + trainer as\nlow-priority process", "behind home router", 0.35),
]
for t, s, n, y in peers:
    box(ax, 5.05, y, 1.2, 1.0, "", fc="white")
    ax.text(5.65, y + 0.83, t, ha="center", fontsize=7.2, fontweight="bold", zorder=4)
    ax.text(5.65, y + 0.5, s, ha="center", va="center", fontsize=6.9, zorder=4, linespacing=1.2)
    ax.text(5.65, y + 0.14, n, ha="center", fontsize=6.4, color=G1, style="italic", zorder=4)

# arrows users <-> caddy
arrow(ax, (1.3, 3.3), (1.9, 3.55), style="<|-|>", ms=6)
label(ax, 1.6, 3.62, "HTTPS", fs=6.8, bg=True)
ax.plot([1.3, 1.6, 1.6], [1.15, 1.15, 3.42], color=INK, lw=LW, zorder=5)
arrow(ax, (1.6, 3.42), (1.9, 3.42), ms=6)
arrow(ax, (1.6, 1.15), (1.3, 1.15), ms=6)
# peers -> caddy (outbound only)
for y, yt in ((3.25, 3.62), (2.05, 3.52), (0.85, 3.42)):
    arrow(ax, (5.05, y), (4.45, yt), style="-|>", ms=7, color=ACC, lw=0.9)
label(
    ax,
    4.95,
    4.25,
    "agents dial out only: heartbeat (1 s), claim / renew,"
    + "\n"
    + "logs, metrics, checkpoints — no inbound port",
    fs=6.5,
    color=ACC,
)
fig.savefig(FIG / "fig_architecture_jgc.png")
plt.close(fig)


def load(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def results(p):
    d = load(p)
    return d.get("results", d)


R = str(ROOT / "bench" / "report") + "/"
RR = R + "real/"
rng = np.random.default_rng(7)

# ---- Fig 6.1 JCT by strategy -------------------------------------------------
d = load(RR + "20261012T113210-placement-placement2gpu-cpu.json")
by = collections.defaultdict(list)
for j in d["jobs"]:
    by[j["scheduler"]].append(j)
order = [
    ("adaptive", "Adaptive (full)"),
    ("adaptive_no_load", r"w/o load ($\alpha$ = 0)"),
    ("adaptive_no_reliability", r"w/o reliability ($\beta$ = 0)"),
    ("adaptive_no_latency", r"w/o latency ($\gamma$ = 0)"),
    ("adaptive_no_speed", r"w/o speed ($\delta$ = 0)"),
    ("least_loaded", "Least-loaded"),
    ("round_robin", "Round-robin"),
]
fig, ax = plt.subplots(figsize=(2.75, 2.9))
for k, (key, _lab) in enumerate(order):
    y = len(order) - 1 - k
    js = by[key]
    x = np.array([j["jct_s"] for j in js])
    gpu = np.array(["node-03" in j["nodes"] for j in js])
    jit = rng.uniform(-0.17, 0.17, len(x))
    ax.scatter(
        x[gpu],
        y + jit[gpu],
        s=16,
        marker="o",
        facecolor=ACC,
        edgecolor="white",
        linewidth=0.4,
        zorder=3,
    )
    ax.scatter(
        x[~gpu],
        y + jit[~gpu],
        s=18,
        marker="s",
        facecolor="white",
        edgecolor=ACC2,
        linewidth=0.9,
        zorder=3,
    )
    m = x.mean()
    ci = tdist.ppf(0.975, len(x) - 1) * x.std(ddof=1) / math.sqrt(len(x))
    ax.plot([m - ci, m + ci], [y, y], color=INK, lw=1.0, zorder=4)
    ax.plot([m, m], [y - 0.28, y + 0.28], color=INK, lw=1.6, zorder=4)
    ax.text(141, y, f"{m:5.1f} s", va="center", ha="right", fontsize=8.5, color=INK)
ax.set_yticks(range(len(order)))
ax.set_yticklabels([name for _, name in order][::-1])
ax.set_xlim(0, 142)
ax.set_xlabel("Job completion time (s)")
ax.scatter([], [], s=16, marker="o", facecolor=ACC, edgecolor="white", label="GPU laptop")
ax.scatter(
    [],
    [],
    s=18,
    marker="s",
    facecolor="white",
    edgecolor=ACC2,
    linewidth=0.9,
    label="CPU-only laptop",
)
ax.plot([], [], color=INK, lw=1.0, label="mean and 95% CI")
ax.legend(
    loc="upper center",
    bbox_to_anchor=(0.36, 1.16),
    ncol=3,
    handletextpad=0.3,
    columnspacing=1.0,
    fontsize=8,
)
ax.xaxis.grid(True)
ax.set_axisbelow(True)
ax.tick_params(axis="y", length=0)
fig.savefig(FIG / "fig_jgc_jct.png")
plt.close(fig)

# ---- Fig 6.2 recovery timeline ----------------------------------------------
tr = (
    load(RR + "20261230T130925-crash-kill.json")["trials"]
    + load(RR + "20261230T135235-crash-cut.json")["trials"]
)
tr = sorted(tr, key=lambda t: (t["fault"] == "cut", "expired" in t["detail"], t["detect_s"]))
fig, ax = plt.subplots(figsize=(2.85, 3.5))
N = len(tr)
for i, t in enumerate(tr):
    y = N - i
    ax.plot(
        [0, t["detect_s"]],
        [y, y],
        color=ACC2 if "expired" in t["detail"] else G3,
        lw=2.4,
        solid_capstyle="butt",
        zorder=1,
    )
    ax.plot(
        [t["detect_s"], t["restart_s"]], [y, y], color=G2, lw=2.4, solid_capstyle="butt", zorder=1
    )
    ax.plot(
        [t["restart_s"], t["resumed_s"]], [y, y], color=ACC, lw=2.4, solid_capstyle="butt", zorder=1
    )
    ax.scatter([0], [y], marker="x", color=ACC2, s=22, lw=1.1, zorder=3)
    ax.text(
        t["resumed_s"] + 0.35,
        y,
        f"{t['resumed_from_step']} (−{t['est_step_at_fault'] - t['resumed_from_step']})",
        va="center",
        fontsize=7.8,
        color=G1,
    )
ax.set_yticks(range(1, N + 1))
count = {"kill": 0, "cut": 0}
names = []
for t in tr:
    count[t["fault"]] += 1
    names.append(f"{t['fault']} {count[t['fault']]}")
ax.set_yticklabels(names[::-1])
ax.axhline(count["cut"] + 0.5, color=G2, lw=0.6, ls=":")
ax.set_ylim(0.3, N + 0.7)
ax.set_xlim(-0.8, 43)
ax.set_xlabel("Seconds after the machine's last heartbeat")
h = [
    Line2D([], [], marker="x", ls="", color=ACC2, label="last heartbeat"),
    Line2D([], [], color=G3, lw=3, label="until detector fires"),
    Line2D([], [], color=ACC2, lw=3, label="until lease expires"),
    Line2D([], [], color=G2, lw=3, label="new lease, trainer start"),
    Line2D([], [], color=ACC, lw=3, label="checkpoint restore"),
]
ax.legend(
    handles=h,
    loc="lower center",
    bbox_to_anchor=(0.46, -0.42),
    ncol=3,
    fontsize=7.8,
    handlelength=1.6,
    columnspacing=1.0,
)
ax.tick_params(axis="y", length=0)
fig.savefig(FIG / "fig_jgc_recovery.png")
plt.close(fig)

# ---- heartbeat data -----------------------------------------------------------
ts = collections.defaultdict(list)
for r in csv.DictReader(Path(RR + "20261012-heartbeats.csv").read_text().splitlines()):
    ts[r["node"]].append(datetime.fromisoformat(r["ts"].replace("+00", "+00:00")).timestamp())
iv = {n: np.diff(sorted(v)) for n, v in ts.items()}
CAP = 120.0
ivc = {n: v[v <= CAP] for n, v in iv.items()}

fig, ax = plt.subplots(figsize=(3.5, 2.9))
labels = {
    "node-02": "node-02, hotspot",
    "node-03": "node-03, hotspot",
    "node-06": "node-06, LAN",
    "node-07": "node-07, LAN",
    "node-08": "node-08, LAN",
}
styles = {
    "node-02": (ACC2, "-"),
    "node-03": (ACC, "-"),
    "node-06": (G1, "--"),
    "node-07": (G2, ":"),
    "node-08": (INK, "-."),
}
for n in sorted(ivc):
    v = np.sort(ivc[n])
    c = 1 - np.arange(len(v)) / len(v)
    ax.step(v, c, where="post", color=styles[n][0], ls=styles[n][1], lw=1.1, label=labels[n])
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(0.8, 130)
ax.set_ylim(3e-5, 1.3)
ax.set_xlabel("Heartbeat inter-arrival interval $x$ (s)")
ax.set_ylabel("P(interval > $x$)")
ax.axvline(1.0, color=G3, lw=0.6, zorder=0)
ax.legend(loc="lower left", fontsize=8, handlelength=2.2)
ax.yaxis.grid(True, which="major")
ax.set_axisbelow(True)
fig.savefig(FIG / "fig_jgc_ccdf.png")
plt.close(fig)

# Trade-off curve: plotted from numbers.json (computed by analysis.py), so the
# figure and the text use the same replay.
NUM = load(Path(__file__).resolve().parent / "numbers.json")
curve = NUM["detector_curve"]
P = [c["pause_s"] for c in curve]
xs = [c["median_detect_s"] for c in curve]
ys = [c["false_per_node_hour"] for c in curve]
fig, ax = plt.subplots(figsize=(3.2, 2.9))
ax.plot(xs, ys, color=ACC, lw=1.2, marker="o", ms=3.8, mfc="white", mec=ACC, mew=1.0)
for p, x, y in zip(P, xs, ys, strict=False):
    if p in (0, 2, 8, 15):
        ax.annotate(
            f"p = {p:g} s", (x, y), xytext=(5, 4), textcoords="offset points", fontsize=8, color=G1
        )
i2, i8 = P.index(2.0), P.index(8.0)
ax.scatter([xs[i2]], [ys[i2]], marker="s", s=30, color=ACC2, zorder=4, label="default, p = 2 s")
ax.scatter([xs[i8]], [ys[i8]], marker="D", s=28, color=INK, zorder=4, label="deployed, p = 8 s")
FA = NUM["fleet_aware"]
fx = [v["aware"]["median_detect_s"] for v in FA.values()]
fy = [v["aware"]["false_per_node_hour"] for v in FA.values()]
ax.plot(
    fx,
    fy,
    color=ACC2,
    lw=1.2,
    ls="--",
    marker="^",
    ms=3.8,
    mfc="white",
    mec=ACC2,
    mew=1.0,
    label="fleet-aware, hold of at most 10 s",
)
ax.set_xlabel("Median time to declare a crash (s)")
ax.set_ylabel("False suspicions per node-hour")
ax.set_xlim(2, 19.5)
ax.set_ylim(0, 24.5)
ax.legend(loc="upper right", fontsize=7.8)
ax.yaxis.grid(True)
ax.set_axisbelow(True)
fig.savefig(FIG / "fig_jgc_tradeoff.png")
plt.close(fig)

# ---- Scheduler pass flow ----------------------------------------------------
fig, ax = canvas(6.2, 4.3)


def node(x, y, w, h, t, fc="white", ec=INK, bold=False):
    box(ax, x, y, w, h, t, fs=7.6, fc=fc, ec=ec, bold=bold)


def diamond(cx, cy, w, h, t):
    from matplotlib.patches import Polygon

    ax.add_patch(
        Polygon(
            [(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)],
            closed=True,
            fc=G4,
            ec=INK,
            lw=LW,
            zorder=2,
        )
    )
    ax.text(cx, cy, t, ha="center", va="center", fontsize=7.2, zorder=3, linespacing=1.15)


node(2.1, 3.85, 2.0, 0.34, "Next waiting job (oldest first)", bold=True)
arrow(ax, (3.1, 3.85), (3.1, 3.62))
node(
    1.75,
    3.2,
    2.7,
    0.42,
    "Hard filters: online, fresh heartbeat, idle,\nenough GPU memory; gives candidate set $E$",
)
arrow(ax, (3.1, 3.2), (3.1, 2.98))
diamond(3.1, 2.6, 2.9, 0.76, "One-machine job, and run time\nmeasured on every idle machine?")
diamond(3.1, 1.55, 2.5, 0.8, "Would a busy machine $b$\nfinish $j$ sooner?")
arrow(ax, (3.1, 2.22), (3.1, 1.95))
label(ax, 3.25, 2.08, "yes", fs=7, italic=False)
node(4.85, 1.33, 1.25, 0.44, "Hold $j$; add its run\ntime to $b$'s queue", fc="#f4f6f9", ec=ACC)
arrow(ax, (4.35, 1.55), (4.85, 1.55), color=ACC)
label(ax, 4.6, 1.68, "yes", fs=7, italic=False, color=ACC)
node(
    1.6,
    0.42,
    3.0,
    0.5,
    "Score each machine in $E$:\n"
    "$S_i = \\alpha L_i - \\beta R_i + \\gamma D_i + \\delta C_i$; pick the lowest",
)
arrow(ax, (3.1, 1.15), (3.1, 0.92))
label(ax, 3.25, 1.04, "no", fs=7, italic=False)
ax.plot([1.65, 0.75, 0.75], [2.6, 2.6, 0.67], color=INK, lw=LW, zorder=1)
arrow(ax, (0.75, 0.67), (1.6, 0.67))
label(ax, 1.15, 2.73, "no: place greedily", fs=7, italic=False)
node(4.85, 0.42, 1.25, 0.5, "PENDING lease at\nepoch $e_j + 1$", fc=G4)
arrow(ax, (4.6, 0.67), (4.85, 0.67))
fig.savefig(FIG / "fig_jgc_scheduler.png")
plt.close(fig)

# ---- Fig 6.5 queue throughput ---------------------------------------------
fig, ax = plt.subplots(figsize=(5.6, 2.9))
for f, lab, c, ls in [
    ("20261012T115843-scaling-n1-gpu.json", "GPU laptop alone", ACC, "-"),
    (
        "20261012T115129-scaling-n2-gpu+cpu.json",
        "GPU + CPU-only laptop, greedy placement",
        ACC2,
        "--",
    ),
]:
    s = load(RR + f)
    t0 = min(j["submitted"] for j in s["jobs"])
    fin = sorted((j["finished"] - t0, j["nodes"][0]) for j in s["jobs"])
    x = [0] + [a for a, _ in fin]
    y = list(range(len(fin) + 1))
    ax.step(
        x,
        y,
        where="post",
        color=c,
        ls=ls,
        lw=1.3,
        label=f"{lab} (makespan {s['makespan_s']:.0f} s)",
    )
    for k, (a, nd) in enumerate(fin):
        if nd == "node-02":
            ax.scatter(
                [a], [k + 1], marker="s", s=20, facecolor="white", edgecolor=ACC2, zorder=4, lw=0.9
            )
ax.scatter(
    [],
    [],
    marker="s",
    s=20,
    facecolor="white",
    edgecolor=ACC2,
    label="job that ran on the CPU-only laptop",
)
ax.set_xlabel("Time since the 12 jobs were submitted (s)")
ax.set_ylabel("Jobs completed")
ax.set_xlim(0, 350)
ax.set_ylim(0, 12.8)
ax.set_yticks(range(0, 13, 2))
ax.legend(loc="lower right", fontsize=8)
ax.yaxis.grid(True)
ax.set_axisbelow(True)
fig.savefig(FIG / "fig_jgc_queue.png")
plt.close(fig)

# ---- Fig 6.6 controlled validation ------------------------------------------
lat = results(R + "20261002T192259-latency_placement.json")["placement_by_scheduler"]
rel = results(R + "20260728T155702-reliability_placement.json")["placement_by_scheduler"]
pre = results(R + "20260728T154205-reliability_placement.json")["placement_by_scheduler"]
print(
    "pre",
    {k: v.get("placed_on_healthy") for k, v in pre.items()},
    "rel",
    {k: v.get("placed_on_healthy") for k, v in rel.items()},
)
fig, axs = plt.subplots(1, 2, figsize=(6.0, 2.6))
sch = ["adaptive", "least_loaded", "round_robin"]
nm = ["Adaptive", "Least-\nloaded", "Round-\nrobin"]
cols = [ACC, G2, G3]
for ax, (data, key, tot, ttl) in zip(
    axs,
    [
        (rel, "placed_on_healthy", 6, "(a) Reliable vs failing agent"),
        (lat, "placed_on_near", 10, "(b) Near vs +100 ms agent"),
    ],
    strict=False,
):
    v = [data[s][key] for s in sch]
    ax.bar(range(3), v, color=cols, edgecolor=INK, linewidth=0.6, width=0.6)
    for i, x in enumerate(v):
        ax.text(i, x + tot * 0.02, f"{x}/{tot}", ha="center", fontsize=8.5)
    ax.axhline(tot / 2, color=G1, lw=0.6, ls=":")
    pass
    ax.set_xticks(range(3))
    ax.set_xticklabels(nm)
    ax.set_ylim(0, tot * 1.15)
    ax.set_title(ttl, fontsize=9, loc="left")
    ax.tick_params(axis="x", length=0)
axs[0].set_ylabel("Jobs placed on the better agent")
axs[0].plot([-0.3, 0.3], [3, 3], color=ACC2, lw=1.4, ls="--", zorder=5)
axs[0].annotate(
    "before the\nnormalisation fix",
    (0.3, 3),
    xytext=(0.62, 4.3),
    textcoords="data",
    fontsize=7.5,
    color=ACC2,
    arrowprops=dict(arrowstyle="-", lw=0.5, color=ACC2),
)
fig.tight_layout(w_pad=2.0)
fig.savefig(FIG / "fig_jgc_controlled.png")
plt.close(fig)

# ---- Fig 6.7 scalability -----------------------------------------------------
sc = results(R + "20261002T191552-scalability.json")["by_fleet_size"]
n = [r["agents"] for r in sc]
fig, axs = plt.subplots(1, 2, figsize=(6.0, 2.6))
ax = axs[0]
ax.plot(
    n,
    [r["submit_to_scheduled_ms"]["median"] for r in sc],
    marker="o",
    ms=3.5,
    color=ACC,
    label=r"submit $\rightarrow$ scheduled (median)",
)
ax.plot(
    n,
    [r["background_passes"]["scheduler_pass"]["mean_ms"] for r in sc],
    marker="s",
    ms=3.5,
    color=G1,
    ls="--",
    label="scheduler pass (mean)",
)
ax.plot(
    n,
    [r["background_passes"]["failure_detector_pass"]["mean_ms"] for r in sc],
    marker="^",
    ms=3.5,
    color=ACC2,
    ls="-.",
    label="detector pass (mean)",
)
ax.set_xscale("log", base=2)
ax.set_xticks(n)
ax.set_xticklabels(n)
ax.set_ylim(0, 25)
ax.set_xlabel("Agents in the fleet")
ax.set_ylabel("Latency (ms)")
ax.legend(fontsize=7.5, loc="upper left")
ax.set_title("(a) Control-plane latency", fontsize=9, loc="left")
ax.yaxis.grid(True)
ax.set_axisbelow(True)
ax.minorticks_off()
ax = axs[1]
ax.plot(
    n,
    [r["orchestrator_cpu_percent_mean"] for r in sc],
    marker="o",
    ms=3.5,
    color=ACC,
    label="CPU (%)",
)
ax2 = ax.twinx()
ax2.spines["right"].set_visible(True)
ax2.plot(
    n,
    [r["orchestrator_memory_mib_max"] for r in sc],
    marker="s",
    ms=3.5,
    color=G1,
    ls="--",
    label="memory (MiB, peak)",
)
ax.set_xscale("log", base=2)
ax.set_xticks(n)
ax.set_xticklabels(n)
ax.minorticks_off()
ax.set_ylim(0, 30)
ax2.set_ylim(0, 120)
ax.set_xlabel("Agents in the fleet")
ax.set_ylabel("Coordinator CPU (%)")
ax2.set_ylabel("Coordinator memory (MiB)")
ax.set_title("(b) Coordinator resources", fontsize=9, loc="left")
h1, l1 = ax.get_legend_handles_labels()
h2, l2 = ax2.get_legend_handles_labels()
ax.legend(h1 + h2, l1 + l2, fontsize=7.5, loc="upper left")
fig.tight_layout(w_pad=1.5)
fig.savefig(FIG / "fig_jgc_scalability.png")
plt.close(fig)
print(
    "scal",
    [
        (
            r["agents"],
            r["submit_to_scheduled_ms"]["median"],
            r["background_passes"]["scheduler_pass"]["mean_ms"],
            r["background_passes"]["failure_detector_pass"]["mean_ms"],
            r["orchestrator_cpu_percent_mean"],
            r["orchestrator_memory_mib_max"],
            r["nodes_falsely_declared_dead"],
            r["request_handling"]["heartbeat"]["mean_ms"],
            r["request_handling"]["lease_claim"]["mean_ms"],
        )
        for r in sc
    ],
)

# ---- Fig 6.8 GPU utilisation ---------------------------------------------------
runs = (
    results(R + "20261002T175843-gpu_utilization.json")["runs"]
    + results(R + "20261002T182653-gpu_utilization_custom.json")["runs"]
)
print(
    [
        (
            r["label"],
            r["training_phase"]["mean_percent"],
            r["training_phase"]["p10_percent"],
            r["whole_run"]["mean_percent"],
            r.get("final_test_accuracy"),
        )
        for r in runs
    ]
)
nice = {
    "mnist-batch64": "MNIST\nbatch 64",
    "cifar10-batch64": "CIFAR-10\nbatch 64",
    "cifar10-batch256": "CIFAR-10\nbatch 256",
    "intel-scenes-batch64": "Intel scenes\nbatch 64",
    "intel-scenes-batch256": "Intel scenes\nbatch 256",
}
fig, ax = plt.subplots(figsize=(6.0, 2.7))
x = np.arange(len(runs))
w = 0.36
tp = [r["training_phase"]["mean_percent"] for r in runs]
wr = [r["whole_run"]["mean_percent"] for r in runs]
ax.bar(x - w / 2, tp, w, color=ACC, edgecolor=INK, lw=0.5, label="training phase (mean)")
ax.bar(
    x + w / 2,
    wr,
    w,
    color=G3,
    edgecolor=INK,
    lw=0.5,
    label="whole run, incl. container start (mean)",
)
for i, v in enumerate(tp):
    ax.text(i - w / 2, v + 1.5, f"{v:.0f}", ha="center", fontsize=8)
for i, v in enumerate(wr):
    ax.text(i + w / 2, v + 1.5, f"{v:.0f}", ha="center", fontsize=8, color=G1)
ax.axhline(80, color=ACC2, lw=0.8, ls="--")
ax.text(-0.5, 81.2, "80% target", ha="left", fontsize=8, color=ACC2)
ax.set_xticks(x)
ax.set_xticklabels([nice.get(r["label"], r["label"]) for r in runs])
ax.set_ylim(0, 108)
ax.set_ylabel("GPU utilisation (%)")
ax.legend(loc="upper left", fontsize=8, ncol=2, bbox_to_anchor=(0, 1.15))
ax.tick_params(axis="x", length=0)
fig.savefig(FIG / "fig_jgc_gpu.png")
plt.close(fig)


# ---- Deferral: paired makespans and one pair's schedule --------------------------
def mct(s, r):
    return load(next(Path(RR).glob(f"*scaling-mctlab-{s}-r{r}.json")))


fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.6, 2.75), gridspec_kw={"width_ratios": [1, 2.3]})
a = [mct("adaptive", r)["makespan_s"] for r in range(1, 6)]
g = [mct("adaptive_no_defer", r)["makespan_s"] for r in range(1, 6)]
for x, y in zip(g, a, strict=False):
    ax.plot([0, 1], [x, y], color=G2, lw=0.9, zorder=2)
ax.scatter([0] * 5, g, marker="s", s=22, facecolor="white", edgecolor=ACC2, lw=1.0, zorder=3)
ax.scatter([1] * 5, a, marker="o", s=22, color=ACC, zorder=3)
ax.set_xticks([0, 1])
ax.set_xticklabels(["Greedy", "Deferral"])
ax.set_xlim(-0.35, 1.35)
ax.set_ylim(0, 210)
ax.set_ylabel("Makespan of 12 jobs (s)")
ax.set_title("(a) Five pairs", fontsize=9, loc="left")
ax.yaxis.grid(True)
ax.set_axisbelow(True)
rows, y = [], 0
for s, lab, c in (("adaptive_no_defer", "Greedy", ACC2), ("adaptive", "Deferral", ACC)):
    d2 = mct(s, 2)
    t0 = min(j["submitted"] for j in d2["jobs"])
    for n, nm in (("node-12", "T4 (a)"), ("node-13", "T4 (b)"), ("node-02", "CPU laptop")):
        for j in d2["jobs"]:
            if j["nodes"][-1] == n:
                st0 = j["submitted"] + j["wait_s"] - t0
                bx.barh(
                    -y,
                    j["finished"] - t0 - st0,
                    left=st0,
                    height=0.62,
                    color=c if n != "node-02" else "white",
                    edgecolor=c,
                    lw=0.9,
                    alpha=1 if n == "node-02" else 0.75,
                )
        rows.append((-y, f"{lab}: {nm}"))
        y += 1
    bx.axvline(d2["makespan_s"], color=c, lw=0.9, ls="--")
    y += 0.5
bx.set_yticks([r[0] for r in rows])
bx.set_yticklabels([r[1] for r in rows], fontsize=8)
bx.set_xlabel("Time since the 12 jobs were submitted (s)")
bx.set_xlim(0, 200)
bx.set_title("(b) Schedules of pair 2", fontsize=9, loc="left")
bx.tick_params(axis="y", length=0)
fig.tight_layout(w_pad=1.2)
fig.savefig(FIG / "fig_jgc_deferral.png")
plt.close(fig)

# ---- Placement on five machines ---------------------------------------------------
d5 = load(next(Path(RR).glob("*placement-lab5.json")))["jobs"]
mk = {
    "node-08": ("o", ACC, "node-08"),
    "node-13": ("^", G1, "node-13"),
    "node-14": ("D", "#4b8b3b", "node-14"),
    "node-03": ("v", "#8c4fa3", "node-03"),
    "node-02": ("s", ACC2, "node-02"),
}
fig, ax = plt.subplots(figsize=(2.75, 2.4))
o5 = [
    ("adaptive", "Adaptive (full)"),
    ("adaptive_no_speed", r"w/o speed ($\delta$ = 0)"),
    ("least_loaded", "Least-loaded"),
    ("round_robin", "Round-robin"),
]
for k, (key, _lab) in enumerate(o5):
    y = 3 - k
    js = [j for j in d5 if j["scheduler"] == key]
    x = np.array([j["jct_s"] for j in js])
    for j, dy in zip(js, np.linspace(-0.2, 0.2, len(js)), strict=False):
        m_, c_, _ = mk[j["nodes"][-1]]
        ax.scatter(
            [j["jct_s"]],
            [y + dy],
            marker=m_,
            s=20,
            facecolor="white" if m_ == "s" else c_,
            edgecolor=c_,
            lw=0.8,
            zorder=3,
        )
    ax.plot([x.mean()] * 2, [y - 0.3, y + 0.3], color=INK, lw=1.5, zorder=4)
    ax.text(119, y, f"{x.mean():.1f} s", va="center", ha="right", fontsize=8.5)
for m_, c_, lab in mk.values():
    ax.scatter(
        [],
        [],
        marker=m_,
        s=20,
        facecolor="white" if m_ == "s" else c_,
        edgecolor=c_,
        lw=0.8,
        label=lab,
    )
ax.set_yticks(range(4))
ax.set_yticklabels([name for _, name in o5][::-1])
ax.set_xlim(0, 120)
ax.set_ylim(-0.5, 3.5)
ax.set_xlabel("Job completion time (s)")
ax.tick_params(axis="y", length=0)
ax.legend(
    loc="lower center",
    bbox_to_anchor=(0.36, 1.0),
    ncol=5,
    fontsize=8,
    handletextpad=0.2,
    columnspacing=1.0,
)
ax.xaxis.grid(True)
ax.set_axisbelow(True)
fig.savefig(FIG / "fig_jgc_place5.png")
plt.close(fig)

# ---- Coordinator stalls seen from outside ------------------------------------------
pr = next(
    r
    for r in load(RR + "20261223-coordinator-probes.json")["runs"]
    if r["what"].startswith("6 jobs")
)


def sec(v):
    return sum(int(q) * w for q, w in zip(v.split(":"), (3600, 60, 1), strict=False))


T0 = sec("09:57:00")
fig, (ax, bx) = plt.subplots(
    2, 1, figsize=(3.5, 2.8), sharex=True, gridspec_kw={"height_ratios": [2, 1.1]}
)
ax.vlines(
    [sec(t) - T0 for t, _ in pr["coordinator"]["slow_over_2s"]],
    0,
    [v for _, v in pr["coordinator"]["slow_over_2s"]],
    color=ACC,
    lw=1.6,
)
ax.axhline(pr["control"]["max_s"], color=ACC2, lw=0.9, ls="--")
ax.text(66, pr["control"]["max_s"] + 0.8, "control site, slowest reply", fontsize=8, color=ACC2)
ax.set_ylabel("Coordinator\nreply time (s)")
ax.set_ylim(0, 22)
for k, (n, _lab) in enumerate(
    (
        ("node-02", "CPU laptop, hotspot"),
        ("node-12", "cloud notebook A"),
        ("node-13", "cloud notebook B"),
    )
):
    for a_, _b, w in pr["heartbeat_gaps_over_5s"][n]:
        bx.barh(2 - k, w, left=sec(a_) - T0, height=0.6, color=G1)
bx.set_yticks([2, 1, 0])
bx.set_yticklabels(["node-02", "node-12", "node-13"], fontsize=8)
bx.set_xlim(0, 180)
bx.set_ylim(-0.6, 2.6)
bx.set_xlabel("Seconds after 09:57:00 UTC, 23 December")
bx.tick_params(axis="y", length=0)
fig.tight_layout(h_pad=0.4)
fig.savefig(FIG / "fig_jgc_stall.png")
plt.close(fig)

# ---- Deferral at other queue lengths (simulation, from numbers.json) ----------------
Q = NUM["queue_sim"]["by_jobs"]
M = NUM["mct"]
xq = [int(k) for k in Q]
fig, (ax, bx) = plt.subplots(1, 2, figsize=(6.85, 2.35))
ax.plot(xq, [v["greedy"] for v in Q.values()], color=ACC2, lw=1.2, label="greedy")
ax.plot(xq, [v["fast_only"] for v in Q.values()], color=G2, lw=1.0, ls=":", label="notebooks only")
ax.plot(xq, [v["deferral"] for v in Q.values()], color=ACC, lw=1.4, label="deferral")
ax.scatter(
    [12],
    [M["greedy"]["mean"]],
    marker="s",
    s=26,
    facecolor="white",
    edgecolor=ACC2,
    lw=1.1,
    zorder=4,
    label="greedy, measured",
)
ax.scatter(
    [12], [M["mct"]["mean"]], marker="o", s=26, color=ACC, zorder=4, label="deferral, measured"
)
ax.set_xlabel("Jobs in the queue")
ax.set_ylabel("Makespan (s)")
ax.set_xlim(3, 41)
ax.set_ylim(0, 440)
ax.legend(loc="lower right", fontsize=7.5, labelspacing=0.25)
ax.yaxis.grid(True)
ax.set_axisbelow(True)
ax.set_title("(a) three machines, paired runs", fontsize=9)
q5 = NUM["mct5"]["queues"]
x5 = [int(k) for k in q5]
bx.plot(
    x5,
    [v["score_greedy"]["makespan"] for v in q5.values()],
    color=ACC2,
    lw=1.2,
    label="score, no deferral",
)
bx.plot(
    x5,
    [v["deployed"]["makespan"] for v in q5.values()],
    color=ACC,
    lw=1.4,
    label="score with deferral (deployed)",
)
bx.plot(
    x5, [v["mct"]["makespan"] for v in q5.values()], color=INK, lw=1.2, ls="--", label="plain MCT"
)
bx.set_xlabel("Jobs in the queue")
bx.set_ylabel("Makespan (s)")
bx.set_xlim(0, 41)
bx.set_ylim(0, None)
bx.legend(loc="upper left", fontsize=8)
bx.yaxis.grid(True)
bx.set_axisbelow(True)
bx.set_title("(b) five machines, shipped scheduler code", fontsize=9)
fig.tight_layout(w_pad=2.0)
fig.savefig(FIG / "fig_jgc_queuesim.png")
plt.close(fig)
