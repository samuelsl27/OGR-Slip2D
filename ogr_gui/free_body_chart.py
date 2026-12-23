# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The free body of one slice or wedge: the body with its forces, and the
polygon the forces make (v0.1.595, D503).

One drawing for the slices of every method and for the wedges of Sarma's.
It was written twice in ``InterpretWindow``, and both sized the arrows by the
slice and let matplotlib size the axes by the slice too: an arrow whose tip
fell outside was not drawn at all (``annotate`` drops it) while its label
was, beside the axes, belonging to nothing.

The polygon has a scale of its own, in kN/m, and is what tells whether the
body is in equilibrium: the forces the balance has, tip to tail, end where
they began. What is left open is drawn and said.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

import math
import textwrap

from .i18n import tr

#: by the start of the force's name (``ForceArrow.name``), as the canvas
#: and the panels colour them
COLOURS = {
    "W": "black", "Wv": "black", "kv·W": "#7f7f7f", "kh·W": "#7f7f7f",
    "kh·Ws": "#7f7f7f", "Px": "#7f7f7f", "Pw": "#17becf", "Hw": "#17becf",
    "N": "#1f77b4", "N′": "#1f77b4", "U": "#2ca02c", "S": "#d62728",
    "T": "#ff7f0e", "E": "#9467bd", "X": "#8c564b", "Z_L": "#9467bd",
    "Z_R": "#8c564b",
}

#: below this share of the largest force a gap in the polygon is rounding
CLOSED = 1e-6


def force_label(f) -> str:
    """``N=57.3``, with the name of the face for a wedge's E and X (counted
    from 1) and the sign of its convention."""
    name = tr("T (support)") if f.name == "T" else f.name
    if f.face is not None:
        name += "%d" % (f.face + 1)
    value = f.value if f.value is not None else math.hypot(f.fx, f.fy)
    return "%s=%.1f" % (name, value)


def polygon_points(forces) -> list:
    """The corners of the force polygon: the forces of the balance, tip to
    tail from the origin (``n + 1`` points; the last is the resultant)."""
    pts = [(0.0, 0.0)]
    for f in forces:
        x, y = pts[-1]
        pts.append((x + f.fx, y + f.fy))
    return pts


def _place(ax, renderer, items, arrows) -> None:
    """Put each label ``(text, x, y, ux, uy)`` beside its point, the way
    the arrow points first: where it covers neither another label nor an
    arrow, or failing that no other label, and always inside the axes."""
    box = ax.get_window_extent(renderer)
    dots = []
    for x0, y0, x1, y1 in arrows:
        (a, b), (c, d) = ax.transData.transform([(x0, y0), (x1, y1)])
        n = max(int(math.hypot(c - a, d - b) / 4.0), 1)
        dots += [(a + (c - a) * k / n, b + (d - b) * k / n)
                 for k in range(n + 1)]
    taken = []
    for text, x, y, ux, uy in items:
        px, py = ax.transData.transform((x, y))
        ext = text.get_window_extent(renderer)
        w, h = ext.width, ext.height
        first = math.atan2(uy, ux)
        best, cost = (px, py), None
        for ring, gap in enumerate((5.0, 12.0, 22.0, 34.0, 48.0, 64.0)):
            for turn in (0, 30, -30, 60, -60, 90, -90, 130, -130, 180):
                a = first + math.radians(turn)
                cx = px + math.cos(a) * (gap + 0.5 * w)
                cy = py + math.sin(a) * (gap + 0.5 * h)
                b = (cx - 0.5 * w, cy - 0.5 * h, cx + 0.5 * w, cy + 0.5 * h)
                if (b[0] < box.x0 + 2 or b[1] < box.y0 + 2
                        or b[2] > box.x1 - 2 or b[3] > box.y1 - 2):
                    continue
                over = any(b[0] < o[2] and o[0] < b[2] and b[1] < o[3]
                           and o[1] < b[3] for o in taken)
                crossed = any(b[0] - 2 < p < b[2] + 2 and b[1] - 1 < q < b[3] + 1
                              for p, q in dots)
                c = (over, crossed, ring)
                if cost is None or c < cost:
                    best, cost = (cx, cy), c
            if cost is not None and not (cost[0] or cost[1]):
                break
        text.set_position(ax.transData.inverted().transform(best))
        taken.append((best[0] - 0.5 * w, best[1] - 0.5 * h,
                      best[0] + 0.5 * w, best[1] + 0.5 * h))


class _Panel:
    """Axes whose limits hold everything drawn on them at one scale in both
    directions, whatever the size of the window."""

    def __init__(self, ax, points, margin):
        self.ax = ax
        self.points = list(points)
        self.margin = margin
        self.labels: list = []
        self.arrows: list = []
        from matplotlib.ticker import MaxNLocator
        ax.xaxis.set_major_locator(MaxNLocator(5))
        ax.yaxis.set_major_locator(MaxNLocator(6))
        ax.ticklabel_format(useOffset=False)
        ax.grid(True, alpha=0.3)
        ax.set_aspect("equal", adjustable="box")
        self.fit(1.0)

    def arrow(self, x, y, dx, dy, colour):
        self.arrows.append((x, y, x + dx, y + dy))
        # clipped neither by the axes nor by ``annotate``'s own rule: the
        # limits hold it, and if they did not it would show
        self.ax.annotate("", xy=(x + dx, y + dy), xytext=(x, y),
                         annotation_clip=False,
                         arrowprops=dict(arrowstyle="-|>", color=colour,
                                         lw=2.0, shrinkA=0, shrinkB=0),
                         zorder=5)

    def label(self, text, x, y, ux, uy, colour):
        t = self.ax.text(x, y, text, fontsize=8.5, color=colour, ha="center",
                         va="center", zorder=6)
        self.labels.append((t, x, y, ux, uy))

    def fit(self, shape: float) -> None:
        """Limits round the points, of ``shape`` = height/width."""
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        w = max(max(xs) - min(xs), 1e-9)
        h = max(max(ys) - min(ys), 1e-9)
        size = max(w, h / shape) * (1.0 + 2.0 * self.margin)
        cx, cy = 0.5 * (max(xs) + min(xs)), 0.5 * (max(ys) + min(ys))
        self.ax.set_xlim(cx - 0.5 * size, cx + 0.5 * size)
        self.ax.set_ylim(cy - 0.5 * size * shape, cy + 0.5 * size * shape)


def free_body_figure(ring, forces, title, note="", foot="", thrust=None):
    """The figure: the body ``ring`` with ``forces`` on it, and their polygon.

    ``forces`` are ``postprocess.ForceArrow``; the ones with ``balance``
    False (the water on the base, which is part of N) are drawn on the body
    and left out of the polygon. ``thrust`` are the two ends of the line of
    thrust across the slice, or None.
    """
    from matplotlib.figure import Figure
    fig = Figure(figsize=(9.4, 5.2), layout="constrained")
    left, right = fig.subplots(1, 2)

    live = [f for f in forces if math.hypot(f.fx, f.fy) > 1e-9]
    largest = max([math.hypot(f.fx, f.fy) for f in live] + [1e-9])

    # ---- the body ------------------------------------------------------
    xs, ys = [p[0] for p in ring], [p[1] for p in ring]
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-6)
    scale = 0.6 * span / largest
    pts = list(ring)
    for f in live:
        pts += [(f.x, f.y), (f.x + f.fx * scale, f.y + f.fy * scale)]
    body = _Panel(left, pts, 0.16)
    left.fill(xs + xs[:1], ys + ys[:1], color="#d9d9d9", edgecolor="black",
              lw=1.2, alpha=0.5, zorder=1)
    if thrust is not None:
        left.plot([p[0] for p in thrust], [p[1] for p in thrust],
                  color="#9467bd", lw=1.0, ls="--", alpha=0.6, zorder=2)
    for f in live:
        colour = COLOURS.get(f.name, "black")
        dx, dy = f.fx * scale, f.fy * scale
        body.arrow(f.x, f.y, dx, dy, colour)
        body.label(force_label(f), f.x + dx, f.y + dy, dx, dy, colour)
    left.set_title("\n".join([title] + textwrap.wrap(note, 58)), fontsize=9)
    left.set_xlabel("x (m)")
    left.set_ylabel("y (m)")

    # ---- the polygon ---------------------------------------------------
    chain = [f for f in live if f.balance]
    corners = polygon_points(chain)
    poly = _Panel(right, corners, 0.20)
    for f, (x, y) in zip(chain, corners):
        colour = COLOURS.get(f.name, "black")
        poly.arrow(x, y, f.fx, f.fy, colour)
        # beside the middle of its side, on the right of the way it goes
        poly.label(force_label(f), x + 0.5 * f.fx, y + 0.5 * f.fy,
                   f.fy, -f.fx, colour)
    right.plot([0.0], [0.0], "o", ms=5, color="black", zorder=7)
    gap = math.hypot(*corners[-1])
    if gap > CLOSED * largest:
        right.plot([corners[-1][0], 0.0], [corners[-1][1], 0.0], ls=":",
                   lw=1.6, color="#d62728", zorder=4)
        state = tr("Force polygon: open by {0:.3g} kN/m").format(gap)
    else:
        state = tr("Force polygon: closed")
    right.set_title(state, fontsize=9)
    right.set_xlabel(tr("Horizontal force (kN/m)"))
    right.set_ylabel(tr("Vertical force (kN/m)"))
    if foot:
        right.text(0.5, -0.17, textwrap.fill(foot, 72),
                   transform=right.transAxes, fontsize=7.5, ha="center",
                   va="top")

    def layout(_event=None):
        """Limits and labels for the size the figure has now."""
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        renderer = (fig.canvas.get_renderer()
                    if hasattr(fig.canvas, "get_renderer")
                    else FigureCanvasAgg(fig).get_renderer())
        for panel in (body, poly):
            panel.ax.set_aspect("auto")
        fig.get_layout_engine().execute(fig)
        for panel in (body, poly):
            ext = panel.ax.get_window_extent(renderer)
            panel.fit(max(ext.height, 1.0) / max(ext.width, 1.0))
            panel.ax.set_aspect("equal", adjustable="box")
            _place(panel.ax, renderer, panel.labels, panel.arrows)

    fig._free_body_layout = layout
    return fig


def show_free_body(owner, window_title, fig):
    """``fig`` in a non-modal window of ``owner``; returns the window."""
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
    from PySide6.QtWidgets import QDialog, QVBoxLayout
    from .xy_chart import keep_chart
    dlg = QDialog(owner)
    dlg.setWindowTitle(window_title)
    dlg.resize(980, 560)
    canvas = FigureCanvasQTAgg(fig)
    QVBoxLayout(dlg).addWidget(canvas)
    canvas.mpl_connect("resize_event", fig._free_body_layout)
    fig._free_body_layout()
    return keep_chart(owner, dlg)
