# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The note boxes of an Interpret figure (v0.1.624, spec 012 RF-5): the table
of the critical value of each method computed, and the value of one surface
tied to it by a line.

They read the RESULTS, so they are not annotations: an annotation is saved
with the project and says what somebody wrote, and a factor kept there would
outlive the run it came from. These live in the window that shows the run.

A box hangs from its MIDDLE at a point of the model and keeps its size in
pixels. The line of a surface's box goes to that middle, under the box: it
meets its edge at every zoom without being worked out again.

Author: Samuel Sáez López
"""
from __future__ import annotations

from html import escape
from typing import Optional

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPen
from PySide6.QtWidgets import (QGraphicsLineItem, QGraphicsRectItem,
                               QGraphicsTextItem)

#: The key of the table; a surface's box has the index of its label.
TABLE = "table"

#: Dark on white whatever the theme, as the factor's label: the figure goes
#: to a report.
_INK, _PAPER, _RULE = "#202020", "#ffffff", "#606060"
_PAD = 3.0


def note_box(html: str, x: float, y: float, key) -> QGraphicsRectItem:
    """A framed text with its middle at ``(x, y)``, which the canvas lets be
    dragged (``CanvasView.note_dragged``)."""
    text = QGraphicsTextItem()
    font = QFont()
    font.setPointSizeF(8.5)
    text.setFont(font)
    text.setDefaultTextColor(QColor(_INK))
    text.document().setDocumentMargin(_PAD)
    text.setHtml(html)
    size = text.boundingRect()
    text.setPos(-size.width() / 2.0, -size.height() / 2.0)
    # the press goes to the box, which is what moves
    text.setAcceptedMouseButtons(Qt.NoButton)

    box = QGraphicsRectItem(QRectF(-size.width() / 2.0, -size.height() / 2.0,
                                   size.width(), size.height()))
    box.setBrush(QBrush(QColor(_PAPER)))
    box.setPen(QPen(QColor(_RULE), 1.0))
    text.setParentItem(box)
    box.setFlag(box.GraphicsItemFlag.ItemIgnoresTransformations, True)
    box.setFlag(box.GraphicsItemFlag.ItemIsMovable, True)
    box.setCursor(Qt.SizeAllCursor)
    box.setPos(x, y)
    box.setZValue(22.0)
    box._is_note_box = True
    box._note_key = key
    return box


def note_line(x0: float, y0: float, x1: float, y1: float,
              key) -> QGraphicsLineItem:
    """The line from a point of the surface to the middle of its box."""
    line = QGraphicsLineItem(x0, y0, x1, y1)
    pen = QPen(QColor(_RULE), 1.0)
    pen.setCosmetic(True)
    line.setPen(pen)
    line.setZValue(21.5)
    line.setAcceptedMouseButtons(Qt.NoButton)
    line._note_line = key
    return line


def table_html(title: str, rows, current=None) -> str:
    """``rows``: ``(method id, name, value)``; ``current`` in bold."""
    out = ["<b>%s</b><table cellspacing='0' cellpadding='1'>" % escape(title)]
    for mid, name, value in rows:
        cells = (escape(name), escape(value))
        if mid == current:
            cells = tuple("<b>%s</b>" % c for c in cells)
        out.append("<tr><td>%s</td><td align='right'>&nbsp;&nbsp;%s</td>"
                   "</tr>" % cells)
    return "".join(out) + "</table>"


def surface_point(result) -> Optional[tuple]:
    """The middle of the slip surface of ``result``: where the line of its
    box ends."""
    slices = getattr(result, "slices", None) or []
    if slices:
        s = slices[len(slices) // 2]
        return ((s.base_x_left + s.base_x_right) / 2.0,
                (s.base_y_left + s.base_y_right) / 2.0)
    return None
