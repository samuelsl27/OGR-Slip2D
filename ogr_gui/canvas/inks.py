# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The strokes of a result that were written for white paper, on the dark one.

v0.1.644 (D578). The dark theme changed the paper of the canvas and left
what is drawn on it as it was, on purpose: a material or a load is told by
its colour. But a queried surface, its radii and its label are BLACK because
that is the ink of paper, and the arrows of a slice are dark because so is
an ink: over the dark paper they measured between 1.1:1 and 2.8:1.

What is ink takes the ink of the theme, and what has a colour of its own
keeps it. Both get a thin edge of the opposite tone, because a slip surface
crosses the paper, the materials and the map of centres, and no one colour
reads over all of them.

On white paper (the light theme, Export Image, Print) what is ink has its
first colour: ``dress(on_paper=True)`` gives it back.

v0.1.646 (the owner's decisions) -- the arrows have their edge on white paper
too, where the normal and the interslice shear read 2.8:1 and 2.1:1, and the
base shear, red, was lost on the critical surface it lies on. And the
external boundary is ink while it has its default colour.

Author: Samuel Sáez López
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QBrush, QColor, QPainterPath, QPen
from PySide6.QtWidgets import (QGraphicsItem, QGraphicsPathItem,
                               QGraphicsSimpleTextItem)

from ogr_gui.themes import current_theme, theme_color

#: How far the edge shows on each side of a stroke, in pixels.
EDGE_PX = 1.5
#: The edge of a stroke that keeps its own colour.
LIGHT_EDGE = "#ffffff"


def over_dark(on_paper: bool = False) -> bool:
    """Whether the drawing is seen over the dark paper."""
    return not on_paper and current_theme() == "dark"


class Inked:
    """What a path item needs for its stroke to be ink (``use_ink``). The
    edge is an item of its own, behind it and only while it is seen: a
    ``paint`` written here would run for each of the thousands of surfaces of
    a search, which are not ink."""

    _paper_colour = None
    _edge = None
    #: Without it, the ink alone: for a line that has the paper on one side.
    _edged = True

    def use_ink(self) -> None:
        """The pen it has now is ink: its colour is the one of paper."""
        self._paper_colour = QColor(self.pen().color())
        self.dress()

    def use_colour(self, colour) -> None:
        """A colour of its own, the same over any paper."""
        self._paper_colour = None
        if self._edge is not None:
            self._edge.setVisible(False)
        pen = self.pen()
        pen.setColor(QColor(colour))
        self.setPen(pen)

    def dress(self, on_paper: bool = False) -> None:
        if self._paper_colour is None:
            return
        dark = over_dark(on_paper)
        colour = QColor(self._paper_colour)
        if dark:
            colour = QColor(theme_color("ink"))
            colour.setAlpha(self._paper_colour.alpha())
        pen = QPen(self.pen())
        pen.setColor(colour)
        self.setPen(pen)
        if dark and self._edged and self._edge is None:
            self._edge = QGraphicsPathItem(self.path(), self)
            self._edge.setFlag(
                QGraphicsItem.ItemStacksBehindParent, True)
            self._edge.setAcceptedMouseButtons(Qt.NoButton)
        if self._edge is not None:
            pen.setColor(QColor(theme_color("canvas_bg")))
            pen.setWidthF(pen.widthF() + 2.0 * EDGE_PX)
            self._edge.setPen(pen)
            self._edge.setVisible(dark)


class InkedPath(QGraphicsPathItem, Inked):
    """A path that may be ink."""


class ArrowsEdge(QGraphicsPathItem):
    """The light edge of a set of arrows, behind all of them: one for each
    would be painted over the shaft its barbs end on. The same over any
    paper."""

    def __init__(self, segments, width: float) -> None:
        path = QPainterPath()
        for x0, y0, x1, y1 in segments:
            path.moveTo(x0, y0)
            path.lineTo(x1, y1)
        super().__init__(path)
        pen = QPen(QColor(LIGHT_EDGE), width + 2.0 * EDGE_PX)
        pen.setCosmetic(True)
        self.setPen(pen)


class EdgedText(QGraphicsSimpleTextItem):
    """A text in ``colour`` on white paper. Over the dark one, in the ink of
    the theme with a dark edge, or with ``own`` (the red of the critical
    surface) in its colour with a light one."""

    def __init__(self, text: str, colour: str, own: bool = False) -> None:
        super().__init__(text)
        self._colour, self._own = QColor(colour), bool(own)
        self._edge = None
        self.dress()

    def dress(self, on_paper: bool = False) -> None:
        dark = over_dark(on_paper)
        self._edge = None if not dark else QColor(
            LIGHT_EDGE if self._own else theme_color("canvas_bg"))
        self.setBrush(QBrush(QColor(theme_color("ink"))
                             if dark and not self._own else self._colour))

    def paint(self, painter, option, widget=None) -> None:
        if self._edge is None:
            super().paint(painter, option, widget)
            return
        area = self.boundingRect()
        painter.setFont(self.font())
        for dx, dy in ((-1, 0), (1, 0), (0, -1), (0, 1), (0, 0)):
            painter.setPen(QPen(self.brush().color() if dx == dy == 0
                                else self._edge))
            painter.drawText(area.translated(QPointF(dx, dy)),
                             int(Qt.AlignLeft | Qt.AlignTop
                                 | Qt.TextDontClip), self.text())
