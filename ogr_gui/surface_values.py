# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
A quantity of the slice bases drawn on the slip surface itself (spec 012,
RF-4): the diagram a reviewer reads against the geometry, where the chart of
*Show Values Along Surface* reads against an abscissa.

Each value is laid off its slice's base, along the normal that leaves the
sliding mass, so the diagram stands on the stable side and never over the
soil being judged. A negative value goes to the same side by default, as a
magnitude, or to the other one. The largest magnitude takes the size asked,
in pixels or in metres, and the rest are in proportion: two surfaces shown at
once share the scale.

The numbers are the method's (``interpretation.slice_rows`` and
``slice_data``). A slice without one leaves a gap: nothing is interpolated.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from ogr_gui.i18n import tr

#: ``key: (name, unit)``; the names go through ``tr()`` when they are shown.
QUANTITIES = {
    "sigma_n": ("Normal stress on the base", "kPa"),
    "sigma_n_eff": ("Effective normal stress on the base", "kPa"),
    "tau_f": ("Shear strength of the base", "kPa"),
    "strength_friction": ("Frictional part of the strength", "kPa"),
    "strength_cohesion": ("Cohesive part of the strength", "kPa"),
    "tau_m": ("Mobilised shear stress", "kPa"),
    "pore_pressure": ("Pore pressure on the base", "kPa"),
    "base_normal_force": ("Normal force on the base", "kN/m"),
    "weight": ("Weight of the slice", "kN/m"),
}

BARS, LINE = "bars", "line"
EXTREMES, ALL = "extremes", "all"
PIXELS, MODEL = "px", "m"


@dataclass(frozen=True)
class SurfaceValues:
    """What to draw, and how."""

    quantity: str = "sigma_n"
    style: str = BARS
    labels: str = EXTREMES
    #: a negative value on the other side of the surface
    opposite: bool = False
    fill: bool = True
    #: of the largest magnitude, in ``size_unit``
    size: float = 80.0
    size_unit: str = PIXELS


@dataclass
class Diagram:
    """The drawing of one surface, in model coordinates."""

    #: closed outlines (bars) or open lines (line), as lists of points
    strokes: list = field(default_factory=list)
    #: what the fill covers, closed
    areas: list = field(default_factory=list)
    #: ``(x, y, text)``
    labels: list = field(default_factory=list)


def quantity_label(key: str) -> str:
    name, unit = QUANTITIES[key]
    return "%s (%s)" % (tr(name), unit)


def values(result, key: str) -> list:
    """The value of each slice, None where the method gives none."""
    if key in ("strength_friction", "strength_cohesion"):
        from ogr_slip2d.slice_data import slice_data
        return [d[key].value for d in slice_data(result)]
    from ogr_slip2d.interpretation import slice_rows
    return [r[key] for r in slice_rows(result)]


def largest(columns) -> float:
    """The largest magnitude of several lists of values, 0 without one."""
    return max((abs(v) for column in columns for v in column
                if v is not None and math.isfinite(v)), default=0.0)


def diagram(result, spec: SurfaceValues, vals, top: float,
            size: float) -> Diagram:
    """The :class:`Diagram` of ``vals`` along the bases of ``result``, with
    the magnitude ``top`` drawn ``size`` model units long."""
    out = Diagram()
    if not top > 0.0:
        return out
    run: list = []            # the stretch of the line being followed
    runs: list = []
    tips: dict = {}
    for i, (s, v) in enumerate(zip(result.slices, vals)):
        if v is None or not math.isfinite(v):
            if run:
                runs.append(run)
            run = []
            continue
        length = size * abs(v) / top
        if v < 0.0 and spec.opposite:
            length = -length
        dx = length * math.sin(s.base_angle)
        dy = -length * math.cos(s.base_angle)
        a = (s.base_x_left, s.base_y_left)
        b = (s.base_x_right, s.base_y_right)
        mid = (0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1]))
        tips[i] = (mid[0] + dx, mid[1] + dy)
        if spec.style == BARS:
            ring = [a, b, (b[0] + dx, b[1] + dy), (a[0] + dx, a[1] + dy)]
            out.strokes.append(ring + [a])
            out.areas.append(ring)
        run.append((mid, tips[i]))
    if run:
        runs.append(run)
    if spec.style == LINE:
        for run in runs:
            line = [run[0][0]] + [tip for _mid, tip in run] + [run[-1][0]]
            out.strokes.append(line)
            out.areas.append([tip for _m, tip in run]
                             + [mid for mid, _t in reversed(run)])
    unit = QUANTITIES[spec.quantity][1]
    if spec.labels == ALL:
        out.labels = [(*tips[i], "%.2f" % vals[i]) for i in sorted(tips)]
    elif tips:
        hi = max(tips, key=lambda i: vals[i])
        lo = min(tips, key=lambda i: vals[i])
        out.labels = [(*tips[hi], tr("max {0}").format(
            "%.2f %s" % (vals[hi], unit)))]
        if vals[lo] != vals[hi]:
            out.labels.append((*tips[lo], tr("min {0}").format(
                "%.2f %s" % (vals[lo], unit))))
    return out


def diagram_items(d: Diagram, caption: str, x_left: float,
                  spec: SurfaceValues, theme=None) -> list:
    """The graphics items of ``d``, with ``caption`` under it from
    ``x_left``, in the colours of ``theme`` (the active one by default:
    paper is white whatever the screen is)."""
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import (QBrush, QColor, QFont, QPainterPath, QPen,
                               QPolygonF)
    from PySide6.QtWidgets import (QGraphicsPathItem, QGraphicsPolygonItem,
                                   QGraphicsSimpleTextItem)

    from ogr_gui.themes import theme_color
    ink = QColor(theme_color("accent", theme))
    items = []
    if spec.fill:
        soft = QColor(ink)
        soft.setAlpha(60)
        for ring in d.areas:
            item = QGraphicsPolygonItem(QPolygonF([QPointF(*p)
                                                   for p in ring]))
            pen = QPen(soft, 0.0)
            pen.setCosmetic(True)
            item.setPen(pen)
            item.setBrush(QBrush(soft))
            item.setZValue(6.6)
            items.append(item)
    for stroke in d.strokes:
        path = QPainterPath(QPointF(*stroke[0]))
        for p in stroke[1:]:
            path.lineTo(*p)
        item = QGraphicsPathItem(path)
        pen = QPen(ink, 1.2)
        pen.setCosmetic(True)
        item.setPen(pen)
        item.setZValue(6.7)
        items.append(item)
    texts = [(x, y, text, False) for x, y, text in d.labels]
    if d.strokes:
        texts.append((x_left, min(p[1] for stroke in d.strokes
                                  for p in stroke), caption, True))
    for x, y, text, bold in texts:
        item = QGraphicsSimpleTextItem(text)
        font = QFont()
        font.setPointSizeF(8.0)
        font.setBold(bold)
        item.setFont(font)
        item.setBrush(QBrush(QColor(theme_color("ink", theme))))
        item.setFlag(item.GraphicsItemFlag.ItemIgnoresTransformations, True)
        item.setPos(x, y)
        item.setZValue(20.5)
        items.append(item)
    return items
