# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
What Display Options puts over the finite-element mesh: the numbers of its
nodes and elements, and the boundary conditions of the groundwater analysis.

v0.1.640 (D566). All of it in pixels of the screen, so a figure and a zoom
keep it readable, and a text only where it has room: a mesh of thousands of
elements numbered at the scale of the whole model is a black patch.

Author: Samuel Sáez López
"""
from __future__ import annotations

import copy
import math
from typing import Optional

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QFontMetricsF, QPainterPath, QPen
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPathItem

from ogr_core.fem.seepage_data import BCType
from ogr_gui.i18n import tr
from ogr_gui.labels import bc_type_label

NODE_COLOUR = "#0b4a8f"
ELEMENT_COLOUR = "#8a3b00"
BC_COLOUR = "#0a72d4"

#: Half the size of the mark of a condition, in pixels.
MARK_PX = 4.5
#: The length of an infiltration arrow, in pixels.
ARROW_PX = 22.0


def _font() -> QFont:
    font = QFont()
    font.setPointSizeF(7.5)
    return font


# ----------------------------------------------------------------------
class PixelTexts(QGraphicsItem):
    """Many short texts of fixed size, painted by ONE item: a mesh has
    thousands of numbers, and an item for each made the view wait.

    ``rows`` are ``(text, x, y, room)``: a text is painted while ``room``
    metres of the model are at least as wide as it is on the screen. With
    ``room`` None it is painted unless it would fall on one already painted
    (the values of the conditions, equal along a whole side)."""

    def __init__(self, rows, colour: str, offset=(0.0, 0.0),
                 centred: bool = False) -> None:
        super().__init__()
        rows = list(rows)
        self.texts = [r[0] for r in rows]
        self._x = np.array([r[1] for r in rows], dtype=float)
        self._y = np.array([r[2] for r in rows], dtype=float)
        self._room = (None if not rows or rows[0][3] is None
                      else np.array([r[3] for r in rows], dtype=float))
        self._colour = QColor(colour)
        self._offset, self._centred = offset, centred
        metrics = QFontMetricsF(_font())
        self._widths = np.array(
            [metrics.horizontalAdvance(t) for t in self.texts], dtype=float)
        self._ascent, self._height = metrics.ascent(), metrics.height()
        self._rect = QRectF()
        if rows:
            self._rect = QRectF(
                QPointF(self._x.min(), self._y.min()),
                QPointF(self._x.max(), self._y.max()))
        # the exposed part, and not the whole, is what ``paint`` is told
        self.setFlag(QGraphicsItem.ItemUsesExtendedStyleOption, True)
        self.setAcceptedMouseButtons(Qt.NoButton)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._rect

    def shape(self) -> QPainterPath:
        """Nothing to click: what is under the texts is."""
        return QPainterPath()

    def fits(self, scale: float) -> int:
        """How many of the texts have room at ``scale`` pixels per metre."""
        if self._room is None:
            return len(self.texts)
        return int(np.count_nonzero(self._room * scale >= self._widths))

    def paint(self, painter, option, widget=None) -> None:
        if not self.texts:
            return
        world = painter.worldTransform()
        scale = math.hypot(world.m11(), world.m12())
        seen = option.exposedRect
        shown = ((self._x >= seen.left()) & (self._x <= seen.right())
                 & (self._y >= seen.top()) & (self._y <= seen.bottom()))
        if self._room is not None:
            shown &= self._room * scale >= self._widths
        painter.save()
        painter.resetTransform()
        painter.setFont(_font())
        ink, edge = QPen(self._colour), QPen(QColor("#ffffff"))
        taken: list = []
        for i in np.flatnonzero(shown):
            at = world.map(QPointF(self._x[i], self._y[i]))
            x = at.x() + self._offset[0]
            y = at.y() + self._offset[1]
            if self._centred:
                x -= 0.5 * self._widths[i]
                y += 0.5 * self._ascent
            if self._room is None:
                box = QRectF(x - 2.0, y - self._ascent,
                             self._widths[i] + 4.0, self._height)
                if any(box.intersects(other) for other in taken):
                    continue
                taken.append(box)
            # edged in white: over a dark paper, a material and the lines of
            # the mesh, the same ink is read
            painter.setPen(edge)
            for dx, dy in ((-1.0, 0.0), (1.0, 0.0), (0.0, -1.0), (0.0, 1.0)):
                painter.drawText(QPointF(x + dx, y + dy), self.texts[i])
            painter.setPen(ink)
            painter.drawText(QPointF(x, y), self.texts[i])
        painter.restore()


def node_numbers(mesh) -> PixelTexts:
    """The number of each node, beside it: its room is the shortest edge
    that reaches it."""
    room = [math.inf] * len(mesh.nodes)
    for e in mesh.elements:
        a, b, c = e.nodes
        for u, v in ((a, b), (b, c), (c, a)):
            length = mesh.nodes[u].distance_to(mesh.nodes[v])
            room[u] = min(room[u], length)
            room[v] = min(room[v], length)
    return PixelTexts([(str(n.id), n.x, n.y, r)
                       for n, r in zip(mesh.nodes, room)],
                      NODE_COLOUR, offset=(3.0, -3.0))


def element_numbers(mesh) -> PixelTexts:
    """The number of each element, at its centroid: its room is the width of
    the triangle there, two thirds of the side of an equilateral one."""
    rows = []
    for e in mesh.elements:
        x, y = e.centroid(mesh)
        rows.append((str(e.id), x, y, math.sqrt(e.area(mesh))))
    return PixelTexts(rows, ELEMENT_COLOUR, centred=True)


# ----------------------------------------------------------------------
# The boundary conditions
# ----------------------------------------------------------------------
def seepage_conditions(project):
    """A copy of the boundary conditions of ``project``, or the documented
    defaults (Unknown on the ground surface, zero nodal flow on the sides
    and bottom) when it has none for this mesh: what a run would use."""
    from ogr_core.fem.seepage import default_boundary_conditions
    bcs = getattr(project, "seepage_bcs", None)
    mesh = project.fem_mesh
    if bcs is None or not ({b.node_id for b in bcs.nodes}
                           <= set(range(mesh.node_count))):
        return default_boundary_conditions(mesh)
    return copy.deepcopy(bcs)


def _mark(bc_type) -> tuple:
    """``(path, filled)`` of the mark of a type, in pixels with y down."""
    r = MARK_PX
    path = QPainterPath()
    if bc_type in (BCType.TOTAL_HEAD, BCType.ZERO_PRESSURE):
        path.addEllipse(QPointF(0.0, 0.0), r, r)
    elif bc_type == BCType.PRESSURE_HEAD:
        path.addRect(-r, -r, 2 * r, 2 * r)
    elif bc_type == BCType.UNKNOWN:
        path.moveTo(0.0, -r * 1.2)
        for x, y in ((r * 1.2, 0.0), (0.0, r * 1.2), (-r * 1.2, 0.0)):
            path.lineTo(x, y)
        path.closeSubpath()
    else:
        path.moveTo(0.0, -r * 1.2)
        path.lineTo(r * 1.1, r)
        path.lineTo(-r * 1.1, r)
        path.closeSubpath()
    return path, bc_type not in (BCType.ZERO_PRESSURE, BCType.UNKNOWN)


def _condition_text(bc_type, value: float, seepage_face: bool) -> str:
    from ogr_core.fem.bc_targets import needs_value
    text = bc_type_label(bc_type)
    if needs_value(bc_type):
        text += " = %g" % value
    return text + (" · " + tr("Seepage face") if seepage_face else "")


def _on_screen(path, x: float, y: float, tip: str) -> QGraphicsPathItem:
    item = QGraphicsPathItem(path)
    item.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
    item.setPos(x, y)
    item.setPen(QPen(QColor(BC_COLOUR), 1.4))
    item.setToolTip(tip)
    return item


def _inwards(mesh, wanted) -> dict:
    """For each edge ``{a, b}`` wanted, the unit vector across it, into the
    element it is of."""
    found = {}
    for e in mesh.elements:
        a, b, c = e.nodes
        for u, v, w in ((a, b, c), (b, c, a), (c, a, b)):
            key = frozenset((u, v))
            if key not in wanted or key in found:
                continue
            p, q, r = mesh.nodes[u], mesh.nodes[v], mesh.nodes[w]
            nx, ny = -(q.y - p.y), q.x - p.x
            if nx * (r.x - p.x) + ny * (r.y - p.y) < 0.0:
                nx, ny = -nx, -ny
            size = math.hypot(nx, ny) or 1.0
            found[key] = (nx / size, ny / size)
    return found


def _arrow(direction, inflow: bool) -> QPainterPath:
    """An arrow on the middle of a segment, on its outer side: towards it
    when water comes in, away from it when it goes out. In pixels, y down."""
    ox, oy = -direction[0] * ARROW_PX, direction[1] * ARROW_PX
    tip, tail = ((0.0, 0.0), (ox, oy)) if inflow else ((ox, oy), (0.0, 0.0))
    ux = (tip[0] - tail[0]) / ARROW_PX
    uy = (tip[1] - tail[1]) / ARROW_PX
    path = QPainterPath(QPointF(*tail))
    path.lineTo(*tip)
    for side in (1.0, -1.0):
        path.moveTo(*tip)
        path.lineTo(tip[0] - 7.0 * ux + side * 3.5 * uy,
                    tip[1] - 7.0 * uy - side * 3.5 * ux)
    return path


def condition_items(project, marks: bool = True, values: bool = True) -> list:
    """The boundary conditions of ``project``: a mark at each node by its
    type and an arrow on each segment of infiltration, and their values.
    Empty without a mesh."""
    from ogr_core.fem.bc_targets import needs_value
    mesh = getattr(project, "fem_mesh", None)
    if mesh is None or not mesh.element_count or not (marks or values):
        return []
    bcs = seepage_conditions(project)
    items, texts = [], []
    for b in bcs.nodes:
        node = mesh.nodes[b.node_id]
        if marks:
            path, filled = _mark(b.bc_type)
            item = _on_screen(path, node.x, node.y, _condition_text(
                b.bc_type, b.value, b.seepage_face))
            if filled:
                item.setBrush(QBrush(QColor(BC_COLOUR)))
            items.append(item)
        if needs_value(b.bc_type):
            texts.append(("%g" % b.value, node.x, node.y, None))
    segments = [s for s in bcs.segments
                if 0 <= min(s.node_a, s.node_b)
                and max(s.node_a, s.node_b) < mesh.node_count]
    across = _inwards(mesh, {frozenset((s.node_a, s.node_b))
                             for s in segments}) if segments else {}
    for s in segments:
        a, b = mesh.nodes[s.node_a], mesh.nodes[s.node_b]
        x, y = 0.5 * (a.x + b.x), 0.5 * (a.y + b.y)
        if marks:
            direction = across.get(frozenset((s.node_a, s.node_b)),
                                   (0.0, -1.0))
            items.append(_on_screen(
                _arrow(direction, s.q >= 0.0), x, y,
                _condition_text(BCType.INFILTRATION, s.q, s.seepage_face)))
        texts.append(("%g" % s.q, x, y, None))
    if values and texts:
        items.append(PixelTexts(texts, BC_COLOUR,
                                # under the node's number, which is over it
                                offset=(MARK_PX + 3.0, MARK_PX + 7.0)))
    return items


def numbers_note(items, scale: float) -> Optional[str]:
    """What to say of the numbers asked for when none has room at ``scale``
    pixels per metre; None while some do, or none were asked for."""
    if items and not any(item.fits(scale) for item in items):
        return tr("The numbers of the mesh do not fit at this zoom: zoom in "
                  "and they appear.")
    return None
