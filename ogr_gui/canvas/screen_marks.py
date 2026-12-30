# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The marks that say WHERE something is and measure nothing: the centres of
the search grid, the slope limits and the points of a pressure grid.

v0.1.642 (D577). Their size is in pixels, and the view decides it when it
paints. They were turned into metres when the scene was DRAWN, and a zoom
does not draw it again; and they had a least size in metres, half a metre of
arm, which in a slope of 5 m is wider than the pitch of the grid.

Author: Samuel Sáez López
"""
from __future__ import annotations

import math

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QGraphicsItem, QGraphicsPolygonItem

#: Half the width of the cross on a centre of the grid, in pixels.
CROSS_PX = 4.0
#: Half the width of the triangle on a slope limit, in pixels.
LIMIT_PX = 5.0


class CentreCrosses(QGraphicsItem):
    """A cross on each centre of a grid, painted by ONE item: two lines for
    each were 20 000 items with 100 × 100 centres.

    ``pitch`` is the least distance between two centres, in metres. Where
    they are so close on the screen that the crosses would touch, a cross
    shrinks until two pixels are left between it and the next, and it is a
    point when nothing is left of it: a mesh of joined lines covers what is
    under it and shows no centre."""

    def __init__(self, centres, pitch: float, pen: QPen) -> None:
        super().__init__()
        self.centres = [(float(x), float(y)) for x, y in centres]
        self._pitch, self._pen = float(pitch), QPen(pen)
        self._rect = QRectF()
        if self.centres:
            xs, ys = zip(*self.centres)
            self._rect = QRectF(QPointF(min(xs), min(ys)),
                                QPointF(max(xs), max(ys)))
        self._drawn: tuple = (None, [])
        self.setAcceptedMouseButtons(Qt.NoButton)

    def boundingRect(self) -> QRectF:  # noqa: N802
        return self._rect

    def shape(self) -> QPainterPath:
        """Nothing to click: what is under the crosses is."""
        return QPainterPath()

    def half_width(self, scale: float) -> float:
        """Half a cross, in pixels, at ``scale`` pixels per metre."""
        return max(0.0, min(CROSS_PX, 0.5 * self._pitch * scale - 1.0))

    def paint(self, painter, option, widget=None) -> None:
        world = painter.worldTransform()
        scale = math.hypot(world.m11(), world.m12())
        if not self.centres or scale <= 0.0:
            return
        half = self.half_width(scale)
        painter.setPen(self._pen)
        if half < 0.5:
            painter.drawPoints([QPointF(x, y) for x, y in self.centres])
            return
        # in metres of THIS scale, kept while it is the same: a pan paints
        # them again and does not work them out again
        arm = half / scale
        if self._drawn[0] != arm:
            self._drawn = (arm, [
                line for x, y in self.centres
                for line in (QLineF(x - arm, y, x + arm, y),
                             QLineF(x, y - arm, x, y + arm))])
        painter.drawLines(self._drawn[1])


def triangle(x: float, y: float, shape, pen: QPen,
             brush: QBrush) -> QGraphicsPolygonItem:
    """A mark on the point ``(x, y)`` of the model. ``shape`` are its
    corners, in pixels around the point and with y DOWNWARDS: an item that
    ignores the transformation of the view ignores its turn of the y too."""
    item = QGraphicsPolygonItem(QPolygonF([QPointF(*p) for p in shape]))
    item.setFlag(QGraphicsItem.ItemIgnoresTransformations, True)
    item.setPos(x, y)
    item.setPen(pen)
    item.setBrush(brush)
    return item


#: Standing on the ground, with its apex on the limit.
LIMIT_SHAPE = ((-LIMIT_PX, -2.2 * LIMIT_PX), (LIMIT_PX, -2.2 * LIMIT_PX),
               (0.0, 0.0))
#: v0.1.643 (D579) -- around the point where the pressure is known, which is
#: inside it: the proportions it had in metres, as wide as a slope limit. The
#: number goes on its right (``CanvasView._pixel_label``).
PRESSURE_SHAPE = ((-5.0, -5.6), (5.0, -5.6), (0.0, 2.5))
