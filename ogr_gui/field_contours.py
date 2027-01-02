# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The contours of a nodal field, as shapes for the canvas (v0.1.626, D570).

Interpret offered the groundwater fields in its contour options and drew
none of them: with the pore pressure chosen, the map of slip centres was
painted, factors of safety, in the scale of the pressures. This traces the
field over the finite-element mesh with matplotlib's ``tricontourf`` and
``tricontour``, which *Interpret Groundwater* and the PNG of an agent use
too, at the levels of the window's ``ContourSettings`` and in its colours:
the drawing and the legend ask the same object.

Author: Samuel Sáez López
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from ogr_ui.contours import ContourMode, ContourSettings

#: A smooth gradient is this many bands: the eye does not tell them apart.
SMOOTH_BANDS = 96


@dataclass(frozen=True)
class FieldShape:
    """A matplotlib ``Path`` in model coordinates: a band filled with
    ``fill``, or a line of ``stroke`` (``"ink"`` for the theme's)."""
    path: object
    fill: Optional[str] = None
    stroke: Optional[str] = None
    width: float = 1.0
    opacity: float = 1.0


def field_shapes(mesh, values, settings: ContourSettings) -> list:
    """What draws ``values`` (one per node of ``mesh``) as ``settings`` says.

    A value outside the range is drawn in the colour of its end, as
    ``ContourSettings.normalised`` clamps it, so that a narrowed range still
    shows the whole model."""
    mode = settings.mode
    if mode == ContourMode.OFF or not mesh.elements:
        return []
    from matplotlib.figure import Figure
    from matplotlib.tri import Triangulation
    ax = Figure().add_subplot()
    tri = Triangulation([n.x for n in mesh.nodes], [n.y for n in mesh.nodes],
                        [list(e.nodes) for e in mesh.elements])
    out = []
    if mode != ContourMode.LINES:
        n = (SMOOTH_BANDS if mode == ContourMode.SMOOTH
             else max(1, settings.intervals))
        # a range typed with its ends equal is a step at that value: wide
        # enough for its levels to be different numbers
        step = max(settings.span, 1e-9 * abs(settings.vmin)) / n
        levels = [settings.vmin + step * i for i in range(n + 1)]
        # below, the bands and above: the middle of each one
        middles = [settings.vmin + step * (i + 0.5) for i in range(-1, n + 1)]
        bands = ax.tricontourf(tri, values, levels=levels, extend="both")
        for path, middle in zip(bands.get_paths(), middles):
            if len(path.vertices):
                out.append(FieldShape(path, fill=settings.colour_for(middle),
                                      opacity=settings.opacity))
    if mode in (ContourMode.LINES, ContourMode.FILLED_LINES):
        levels = sorted(set(settings.levels()))
        lines = ax.tricontour(tri, values, levels=levels)
        for path, level in zip(lines.get_paths(), levels):
            if len(path.vertices):
                alone = mode == ContourMode.LINES
                out.append(FieldShape(
                    path, stroke=(settings.colour_for(level) if alone
                                  else "ink"),
                    width=2.0 if alone else 0.8, opacity=settings.opacity))
    return out


def shape_item(shape: FieldShape):
    """The graphics item of a shape."""
    from matplotlib.path import Path
    from PySide6.QtCore import Qt
    from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
    from PySide6.QtWidgets import QGraphicsPathItem

    from ogr_ui.themes import theme_color
    path = QPainterPath()
    vertices = shape.path.vertices
    codes = shape.path.codes
    if codes is None:
        codes = [Path.MOVETO] + [Path.LINETO] * (len(vertices) - 1)
    for (x, y), code in zip(vertices, codes):
        if code == Path.MOVETO:
            path.moveTo(float(x), float(y))
        elif code == Path.LINETO:
            path.lineTo(float(x), float(y))
        elif code == Path.CLOSEPOLY:
            path.closeSubpath()
    item = QGraphicsPathItem(path)
    ink = shape.fill or shape.stroke
    colour = QColor(theme_color("ink") if ink == "ink" else ink)
    colour.setAlphaF(max(0.0, min(1.0, float(shape.opacity))))
    if shape.fill is not None:
        item.setBrush(QBrush(colour))
        # antialiasing leaves a hairline between two bands that share an
        # edge; a pen of the band's colour covers it, unless it would show
        pen = QPen(colour, 1.0) if shape.opacity >= 1.0 else QPen(Qt.NoPen)
    else:
        item.setBrush(Qt.NoBrush)
        pen = QPen(colour, shape.width)
    pen.setCosmetic(True)
    item.setPen(pen)
    return item
