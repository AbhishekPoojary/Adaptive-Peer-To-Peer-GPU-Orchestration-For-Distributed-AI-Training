# ruff: noqa: N802, N803, N806, N814, B023, E402, E501
"""Figures 1 and 2. One scene per figure (units: mm at final size) is written as vector PDF,
SVG with live text, 600-dpi PNG and an editable draw.io file."""

import html
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Polygon, Rectangle

OUT = Path(__file__).resolve().parents[1] / "figures"
plt.rcParams.update(
    {"font.family": "Arial", "svg.fonttype": "none", "pdf.fonttype": 42, "svg.hashsalt": "jgc"}
)
INK, DATA = "#1a1a1a", "#4d7196"
FILL = {
    "plain": "#ffffff",
    "svc": "#e4ebf2",
    "store": "#d5d5d5",
    "zone": "none",
    "nat": "#8a8a8a",
    "key": "#e4ebf2",
}


class Scene:
    def __init__(self, name, w, h):
        self.name, self.w, self.h, self.items = name, w, h, []

    def box(
        self,
        x,
        y,
        w,
        h,
        text="",
        kind="plain",
        shape="rect",
        dash=False,
        bold=False,
        top=False,
        rot=0,
        color=INK,
        lw=0.8,
        fs=8,
    ):
        self.items.append(
            (
                "box",
                dict(
                    x=x,
                    y=y,
                    w=w,
                    h=h,
                    text=text,
                    kind=kind,
                    shape=shape,
                    dash=dash,
                    bold=bold,
                    top=top,
                    rot=rot,
                    color=color,
                    lw=lw,
                    fs=fs,
                ),
            )
        )

    def text(self, x, y, s, ha="center", color=INK, fs=8):
        self.items.append(("text", dict(x=x, y=y, s=s, ha=ha, color=color, fs=fs)))

    def line(self, *pts, data=False, both=False, head=True):
        self.items.append(("line", dict(pts=pts, data=data, both=both, head=head)))

    def draw(self):
        mm = 1 / 25.4
        fig = plt.figure(figsize=(self.w * mm, self.h * mm))
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, self.w)
        ax.set_ylim(0, self.h)
        ax.axis("off")
        for kind, a in self.items:
            if kind == "box":
                x, y, w, h = a["x"], a["y"], a["w"], a["h"]
                st = dict(
                    fc=FILL[a["kind"]],
                    ec=a["color"],
                    lw=a["lw"],
                    ls=(0, (4, 2.5)) if a["dash"] else "-",
                    zorder=1 if a["kind"] == "zone" else 3,
                )
                ax.add_patch(
                    Polygon(
                        [(x + w / 2, y + h), (x + w, y + h / 2), (x + w / 2, y), (x, y + h / 2)],
                        **st,
                    )
                    if a["shape"] == "diamond"
                    else Rectangle((x, y), w, h, **st)
                )
                ax.text(
                    x + w / 2,
                    y + h - 1.3 if a["top"] else y + h / 2,
                    a["text"],
                    ha="center",
                    va="top" if a["top"] else "center",
                    rotation=a["rot"],
                    fontsize=a["fs"],
                    weight="bold" if a["bold"] else "normal",
                    color="white" if a["kind"] == "nat" else INK,
                    linespacing=1.12,
                    zorder=5,
                )
            elif kind == "text":
                ax.text(
                    a["x"],
                    a["y"],
                    a["s"],
                    ha=a["ha"],
                    va="center",
                    fontsize=a["fs"],
                    color=a["color"],
                    linespacing=1.12,
                    zorder=6,
                )
            else:
                p, c, lw = a["pts"], DATA if a["data"] else INK, 2.2 if a["data"] else 0.9
                if len(p) > 2:
                    ax.plot(
                        *zip(*p[:-1], strict=False),
                        color=c,
                        lw=lw,
                        solid_joinstyle="miter",
                        solid_capstyle="butt",
                        zorder=4,
                    )
                ax.add_patch(
                    FancyArrowPatch(
                        p[-2],
                        p[-1],
                        arrowstyle=("<|-|>" if a["both"] else "-|>") if a["head"] else "-",
                        mutation_scale=9 if a["data"] else 7.5,
                        color=c,
                        lw=lw,
                        shrinkA=0,
                        shrinkB=0,
                        zorder=4,
                        joinstyle="miter",
                    )
                )
        for ext, kw in (
            ("pdf", {"metadata": {"CreationDate": None}}),
            ("svg", {"metadata": {"Date": None}}),
            ("png", {"dpi": 600}),
        ):
            fig.savefig(OUT / f"{self.name}.{ext}", **kw)
        plt.close(fig)
        self.drawio()

    def drawio(self, k=4.0):
        """draw.io XML; k px per mm, y axis downwards."""
        def Y(y):
            return (self.h - y) * k
        def esc(s):
            return html.escape(html.escape(s).replace("\n", "<br>"), quote=True)
        pt = k * 25.4 / 72
        c = []
        for n, (kind, a) in enumerate(self.items, 2):
            if kind == "box":
                s = (
                    ("rhombus;" if a["shape"] == "diamond" else "rounded=0;")
                    + f"whiteSpace=wrap;html=1;fontFamily=Arial;fontSize={a['fs']*pt:.1f};strokeColor={a['color']};strokeWidth={a['lw']*pt:.1f};"
                    f"fillColor={FILL[a['kind']]};fontColor={'#ffffff' if a['kind']=='nat' else INK};"
                    + ("dashed=1;" if a["dash"] else "")
                    + ("fontStyle=1;" if a["bold"] else "")
                    + ("verticalAlign=top;" if a["top"] else "")
                    + ("horizontal=0;" if a["rot"] else "")
                )
                c.append(
                    f'<mxCell id="{n}" value="{esc(a["text"])}" style="{s}" vertex="1" parent="1"><mxGeometry x="{a["x"]*k:.1f}" y="{Y(a["y"]+a["h"]):.1f}" width="{a["w"]*k:.1f}" height="{a["h"]*k:.1f}" as="geometry"/></mxCell>'
                )
            elif kind == "text":
                w, h = 180, 44
                x = a["x"] * k - {"center": w / 2, "left": 0, "right": w}[a["ha"]]
                c.append(
                    f'<mxCell id="{n}" value="{esc(a["s"])}" style="text;html=1;align={a["ha"]};verticalAlign=middle;fontFamily=Arial;fontSize={a["fs"]*pt:.1f};fontColor={a["color"]};" vertex="1" parent="1"><mxGeometry x="{x:.1f}" y="{Y(a["y"])-h/2:.1f}" width="{w}" height="{h}" as="geometry"/></mxCell>'
                )
            else:
                p = [(x * k, Y(y)) for x, y in a["pts"]]
                s = f"html=1;rounded=0;endFill=1;strokeColor={DATA if a['data'] else INK};strokeWidth={(2.2 if a['data'] else .9)*pt:.1f};endArrow={'block' if a['head'] else 'none'};startArrow={'block' if a['both'] else 'none'};startFill=1;"
                mid = "".join(f'<mxPoint x="{x:.1f}" y="{y:.1f}"/>' for x, y in p[1:-1])
                c.append(
                    f'<mxCell id="{n}" style="{s}" edge="1" parent="1"><mxGeometry relative="1" as="geometry"><mxPoint x="{p[0][0]:.1f}" y="{p[0][1]:.1f}" as="sourcePoint"/><mxPoint x="{p[-1][0]:.1f}" y="{p[-1][1]:.1f}" as="targetPoint"/>'
                    + (f'<Array as="points">{mid}</Array>' if mid else "")
                    + "</mxGeometry></mxCell>"
                )
        (OUT / f"{self.name}.drawio").write_text(
            f'<mxfile><diagram name="{self.name}"><mxGraphModel page="1" pageWidth="{self.w*k:.0f}" pageHeight="{self.h*k:.0f}"><root><mxCell id="0"/><mxCell id="1" parent="0"/>{"".join(c)}</root></mxGraphModel></diagram></mxfile>',
            encoding="utf-8",
        )


s = Scene("fig1_architecture", 174, 80)
s.box(42, 9, 74, 70, "Coordinator (trusted)", kind="zone", dash=True, top=True, bold=True)
s.box(146, 33, 27, 46, "Volunteers\n(untrusted)", kind="zone", dash=True, top=True, bold=True)
s.box(1, 54, 21.5, 14, "Users")
s.box(1, 38, 21.5, 11, "Administrators")
s.box(46, 39, 66, 33, "HTTPS API", kind="svc")
s.box(46, 24, 15, 10, "Scheduler", kind="svc")
s.box(64.5, 24, 15, 10, "Lease\nmanager", kind="svc")
s.box(83, 24, 15, 10, "Failure\ndetector", kind="svc")
s.box(46, 11.5, 52, 7, "Database", kind="store")
s.box(101, 11.5, 11, 22.5, "Object\nstore", kind="store")
s.box(149.5, 56, 20, 13.5, "Agent")
s.box(149.5, 37, 20, 13.5, "Trainer")
s.box(138.5, 33, 3, 46, kind="nat", color="#8a8a8a")
s.text(140, 28.7, "NAT or\nfirewall")
# requests: the arrow starts at the side that opens the connection
s.line((22.5, 64.5), (46, 64.5))
s.text(32.2, 66.8, "jobs")
s.line((22.5, 58), (46, 58), data=True, both=True)
s.text(32.2, 53.6, "datasets,\nmodels")
s.line((22.5, 43.5), (46, 43.5))
s.text(32.2, 45.8, "accounts")
s.line((149.5, 66.5), (112, 66.5))
s.text(127.3, 68.8, "heartbeats")
s.line((149.5, 59.5), (112, 59.5))
s.text(127.3, 61.8, "leases")
s.line((112, 47.5), (149.5, 47.5), data=True)
s.text(127.3, 50.2, "datasets")
s.line((149.5, 40.5), (112, 40.5), data=True, both=True)
s.text(127.3, 43.2, "checkpoints")
s.line((159.5, 56), (159.5, 50.5))
s.line((72, 39), (72, 34))
s.line((61, 29), (64.5, 29))
s.line((83, 29), (79.5, 29))
for x in (53.5, 72, 90.5):
    s.line((x, 24), (x, 18.5), both=True)
s.line((106.5, 39.6), (106.5, 33.4), data=True, both=True)
s.line((42, 4), (52, 4))
s.text(54, 4, "request, drawn from the side that connects", ha="left")
s.line((118, 4), (128, 4), data=True)
s.text(130, 4, "data transfer", ha="left")
s.draw()

d = Scene("fig2_scheduling", 174, 63)
d.box(1, 31, 23, 12, "Oldest\nwaiting job")
d.box(31, 31, 25, 12, "Filter eligible\nidle machines")
d.box(63, 27, 32, 20, "Any machine\nleft?", shape="diamond")
d.box(103, 27, 31, 20, "Run times\nknown?", shape="diamond")
d.box(141, 27, 32, 20, "Busy machine\nsooner?", shape="diamond")
d.box(103.5, 52, 30, 9, "Job keeps waiting", kind="store")
d.box(103.5, 4, 30, 12, "Score idle\nmachines", kind="svc")
d.box(64, 4, 30, 12, "Select lowest\nscore", kind="svc")
d.box(24, 4, 30, 12, "Create lease,\nnext epoch", kind="svc")
d.line((24, 37), (31, 37))
d.line((56, 37), (63, 37))
d.line((95, 37), (103, 37))
d.text(98.5, 39.3, "yes")
d.line((134, 37), (141, 37))
d.text(137, 39.3, "yes")
d.line((79, 47), (79, 56.5), (103.5, 56.5))
d.text(82, 50, "no")
d.line((157, 47), (157, 56.5), (133.5, 56.5))
d.text(146, 58.8, "yes: defer")
d.line((118.5, 27), (118.5, 16))
d.text(121.5, 22, "no")
d.line((157, 27), (157, 10), (133.5, 10))
d.text(160, 22, "no")
d.line((103.5, 10), (94, 10))
d.line((64, 10), (54, 10))
d.draw()
