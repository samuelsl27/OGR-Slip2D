# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The model view as a figure on white paper, for Export Image and Print.

v0.1.603 (D512, D513). Both rendered the SCENE, whose y grows downwards for
Qt; what turns it upwards is the transformation of the VIEW, so the exported
slope had its crest at the bottom. And the rectangle they rendered was the
scene's ``itemsBoundingRect``, which takes the pixels of the items of fixed
size (the letters, the vertices, the texts) for metres.

Here the painter is turned as the view is, and the rectangle is the model's
plus what those items need at the scale of the figure.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QImage, QPainter, QTransform

#: White border around the figure, in its own pixels.
MARGIN_PX = 8.0

#: Pixels per inch a figure is laid out at: the sizes in pixels of the
#: letters and the vertices are meant for a screen, not for a 1200 dpi page.
SCREEN_DPI = 96.0


#: A scale far beyond any drawing's, to tell the two kinds of item apart.
_FAR = 1e6


def _fixed_at(item) -> Optional[QPointF]:
    """The model point an item of fixed size hangs from, or None when the
    item is drawn in metres.

    Asked of its device transformation, under a scale of a million: one that
    ignores the view's (or hangs from one that does) does not grow with it,
    and its own offset in pixels vanishes beside the position. NOT by
    walking ``parentItem()``: with PySide6 6.12, asked of an item without a
    parent, it hands the item to Python, and when the wrapper dies the item
    leaves the scene -- the first version of this emptied the canvas it
    exported."""
    t = item.deviceTransform(QTransform.fromScale(_FAR, _FAR))
    if abs(t.determinant()) > _FAR:
        return None
    return QPointF(t.dx() / _FAR, t.dy() / _FAR)


def _model_rect(items) -> Optional[QRectF]:
    """The rectangle of ``items`` in the model, the ones of fixed size
    counted by their position alone; None when there is nothing."""
    x0 = y0 = float("inf")
    x1 = y1 = float("-inf")
    for item in items:
        at = _fixed_at(item)
        r = item.sceneBoundingRect() if at is None else QRectF(at, at)
        x0, x1 = min(x0, r.left()), max(x1, r.right())
        y0, y1 = min(y0, r.top()), max(y1, r.bottom())
    return None if x1 < x0 else QRectF(x0, y0, x1 - x0, y1 - y0)


def _drawn_rect(items, model: QRectF, scale: float) -> QRectF:
    """What ``items`` cover on the figure, in its pixels, at ``scale``
    pixels per metre: the model and the fixed sizes that stick out of it."""
    to_figure = QTransform.fromScale(scale, -scale)
    rect = to_figure.mapRect(model)
    for item in items:
        if _fixed_at(item) is not None:
            rect = rect.united(item.deviceTransform(to_figure).mapRect(
                item.boundingRect()))
        magnitude = getattr(item, "magnitude_rect", None)
        if magnitude is not None:
            rect = rect.united(magnitude(to_figure))
    return rect


def figure_image(canvas, width: int, height: Optional[int] = None,
                 ratio: float = 1.0) -> Optional[QImage]:
    """The model view of ``canvas`` on white, ``width`` pixels wide; None
    when the canvas shows nothing.

    With ``height``, the figure fits inside ``width`` × ``height`` instead.
    ``ratio`` is how many pixels of the image one of the figure takes: a
    letter keeps its size on paper whatever the resolution."""
    scene = canvas.scene()
    # v0.1.413 (D350) -- white paper: the annotations' stored colours, not
    # the ink the dark theme gives the default one on the screen. The block
    # draws them again, so the items are read inside it.
    with canvas.on_paper():
        items = [i for i in scene.items() if i.isVisible()]
        model = _model_rect(items)
        if model is None:
            return None
        room_w = max(width / ratio - 2.0 * MARGIN_PX, 1.0)
        room_h = (None if height is None
                  else max(height / ratio - 2.0 * MARGIN_PX, 1.0))

        def fits(drawn: QRectF, scale: float) -> float:
            """The scale at which the model and what sticks out of it, which
            does not grow with the scale, fill the room."""
            out = []
            for room, size, total in ((room_w, model.width(), drawn.width()),
                                      (room_h, model.height(),
                                       drawn.height())):
                if room is not None and size > 0.0:
                    fixed = max(total - size * scale, 0.0)
                    # never less than a tenth of the room for the model
                    out.append(max(room - fixed, 0.1 * room) / size)
            return min(out) if out else 1.0

        scale = fits(QRectF(), 0.0)
        # what sticks out depends on where it lands, which depends on the
        # scale: a few rounds settle it to a fraction of a pixel
        for _ in range(4):
            scale = fits(_drawn_rect(items, model, scale), scale)
        drawn = _drawn_rect(items, model, scale)
        page_w = (width / ratio if height is None
                  else min(width / ratio, drawn.width() + 2.0 * MARGIN_PX))
        page_h = drawn.height() + 2.0 * MARGIN_PX
        if height is not None:
            page_h = min(page_h, height / ratio)

        image = QImage(max(1, round(page_w * ratio)),
                       max(1, round(page_h * ratio)), QImage.Format_ARGB32)
        image.setDevicePixelRatio(ratio)
        # White, not transparent: a transparent figure pasted into a report
        # shows whatever is behind it, which is rarely wanted.
        image.fill(Qt.GlobalColor.white)
        # The page, in the pixels of ``_drawn_rect``, and back to the model
        page = QRectF(drawn.center().x() - page_w / 2.0,
                      drawn.center().y() - page_h / 2.0, page_w, page_h)
        back, _ok = QTransform.fromScale(scale, -scale).inverted()
        source = back.mapRect(page)
        painter = QPainter(image)
        try:
            painter.setRenderHint(QPainter.Antialiasing, True)
            # y upwards, as the view's own transformation has it
            painter.translate(QPointF(0.0, page_h))
            painter.scale(1.0, -1.0)
            scene.render(painter, QRectF(0.0, 0.0, page_w, page_h), source,
                         Qt.AspectRatioMode.IgnoreAspectRatio)
        finally:
            painter.end()
    return image
