# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The model view as a figure on white paper, for Export Image and Print; and
as an SVG, on that paper or as it is on the screen (v0.1.638, D562).

v0.1.603 (D512, D513). Both rendered the SCENE, whose y grows downwards for
Qt; what turns it upwards is the transformation of the VIEW, so the exported
slope had its crest at the bottom. And the rectangle they rendered was the
scene's ``itemsBoundingRect``, which takes the pixels of the items of fixed
size (the letters, the vertices, the texts) for metres.

Here the painter is turned as the view is, and the rectangle is the model's
plus what those items need at the scale of the figure.

Author: Samuel Sáez López
"""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QBuffer, QIODevice, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QImage, QPainter, QTransform

from .graphics_items import FocusItem

#: White border around the figure, in its own pixels.
MARGIN_PX = 8.0

#: Pixels per inch a figure is laid out at: the sizes in pixels of the
#: letters and the vertices are meant for a screen, not for a 1200 dpi page.
SCREEN_DPI = 96.0


#: The largest figure without a height of its own (v0.1.609): Qt paints no
#: image of more than 32767 pixels a side, and 150 million pixels are 600 MB.
#: A soil column of 1 x 100 m, 1920 pixels wide, asked for 132224 of height.
MAX_SIDE = 32767
MAX_PIXELS = 150_000_000

#: A scale far beyond any drawing's, to tell the two kinds of item apart.
_FAR = 1e6


def _fixed(item) -> Optional[tuple]:
    """``(x, y, rectangle)`` of an item of fixed size: the model point it
    hangs from and what it covers around it, in pixels with y downwards; or
    None when the item is drawn in metres.

    Asked of its device transformation under two scales, one a million times
    the other: one that ignores the view's (or hangs from one that does) is
    the same size under both. NOT by walking ``parentItem()``: with PySide6
    6.12, asked of an item without a parent, it hands the item to Python,
    and when the wrapper dies the item leaves the scene -- the first version
    of this emptied the canvas it exported."""
    near = item.deviceTransform(QTransform.fromScale(1.0, -1.0))
    far = item.deviceTransform(QTransform.fromScale(_FAR, -_FAR))
    if not abs(far.determinant()) < _FAR * abs(near.determinant()):
        return None
    x = (far.dx() - near.dx()) / (_FAR - 1.0)
    y = -(far.dy() - near.dy()) / (_FAR - 1.0)
    return x, y, near.mapRect(item.boundingRect()).translated(-x, y)


def _in_metres(item) -> QRectF:
    """The rectangle of an item drawn in metres, by its geometry.

    v0.1.609 -- Qt's own adds half the pen, and the pens here are cosmetic:
    2 pixels read as 2 metres left the figure of a model of 1 m mostly
    blank. The margin of the figure has room for them."""
    pen = getattr(item, "pen", None)
    if pen is not None and pen().isCosmetic():
        if hasattr(item, "path"):
            return item.sceneTransform().mapRect(
                item.path().controlPointRect())
        if hasattr(item, "line"):
            line = item.line()
            return item.sceneTransform().mapRect(
                QRectF(line.p1(), line.p2()).normalized())
        if hasattr(item, "polygon"):
            return item.sceneTransform().mapRect(
                item.polygon().boundingRect())
        if hasattr(item, "rect"):
            return item.sceneTransform().mapRect(item.rect())
    return item.sceneBoundingRect()


class _Extent:
    """What the figure has to hold: a rectangle in metres, and the marks of
    fixed size, each a point in metres and a rectangle in pixels."""

    def __init__(self, items) -> None:
        self.marks: list = []
        rects: list = []
        for item in items:
            # v0.1.609 -- a focus object is drawn, and cut at the edge: its
            # line filters as if endless, and one typed from -1000 to 1000
            # left a slope of 50 m 25 pixels wide. Zoom All leaves it out too
            if isinstance(item, FocusItem):
                continue
            fixed = _fixed(item)
            if fixed is None:
                rects.append(_in_metres(item))
            else:
                self.marks.append(fixed)
                rects.append(QRectF(fixed[0], fixed[1], 0.0, 0.0))
            magnitude = getattr(item, "magnitude_rect", None)
            if magnitude is not None:
                # its point is a model one, and its size pixels
                near = magnitude(QTransform.fromScale(1.0, -1.0))
                far = magnitude(QTransform.fromScale(_FAR, -_FAR))
                x = (far.x() - near.x()) / (_FAR - 1.0)
                y = -(far.y() - near.y()) / (_FAR - 1.0)
                self.marks.append((x, y, near.translated(-x, y)))
        # by hand: QRectF.united drops a rectangle without area
        self.empty = not rects
        if rects:
            self.x0 = min(r.left() for r in rects)
            self.x1 = max(r.right() for r in rects)
            self.y0 = min(r.top() for r in rects)
            self.y1 = max(r.bottom() for r in rects)

    def at(self, scale: float) -> QRectF:
        """What is covered on the figure, in its pixels with y downwards, at
        ``scale`` pixels per metre."""
        x0, x1 = self.x0 * scale, self.x1 * scale
        y0, y1 = -self.y1 * scale, -self.y0 * scale
        for x, y, r in self.marks:
            x0 = min(x0, x * scale + r.left())
            x1 = max(x1, x * scale + r.right())
            y0 = min(y0, -y * scale + r.top())
            y1 = max(y1, -y * scale + r.bottom())
        return QRectF(x0, y0, x1 - x0, y1 - y0)

    def scale_for(self, room_w: float, room_h: Optional[float]) -> float:
        """The largest scale at which everything fits the room, by halving:
        what is covered never shrinks as the scale grows.

        v0.1.609 -- it was four rounds of taking off what stuck out, which
        settle at once for a text at the far end of the model and hardly for
        one near the start: both sides of the figure came out cut. Never
        less than a tenth of the room for the model, whatever its texts
        ask: with more than that, the texts are cut."""
        sides = [(room, size) for room, size in
                 ((room_w, self.x1 - self.x0), (room_h, self.y1 - self.y0))
                 if room is not None and size > 0.0]
        if not sides:
            return 1.0
        high = min(room / size for room, size in sides)
        low = 0.1 * high

        def fits(scale: float) -> bool:
            drawn = self.at(scale)
            return drawn.width() <= room_w and (
                room_h is None or drawn.height() <= room_h)

        if fits(high):
            return high
        if not fits(low):
            return low
        for _ in range(50):
            middle = 0.5 * (low + high)
            if fits(middle):
                low = middle
            else:
                high = middle
        return low


def fitting_scale(canvas, width: int, height: int, ratio: float = 1.0,
                  area: Optional[QRectF] = None) -> Optional[float]:
    """The largest scale, in pixels of the layout per metre, at which the
    drawing (or the rectangle ``area`` of it, in metres) fits an image of
    ``width`` × ``height``; None when the canvas shows nothing."""
    room_w = max(width / ratio - 2.0 * MARGIN_PX, 1.0)
    room_h = max(height / ratio - 2.0 * MARGIN_PX, 1.0)
    with canvas.on_paper():
        extent = _Extent([i for i in canvas.scene().items()
                          if i.isVisible()])
    if extent.empty:
        return None
    if area is not None:
        return min(room_w / max(area.width(), 1e-9),
                   room_h / max(area.height(), 1e-9))
    return extent.scale_for(room_w, room_h)


def figure_image(canvas, width: int, height: Optional[int] = None,
                 ratio: float = 1.0, *, scale: Optional[float] = None,
                 centre: Optional[QPointF] = None) -> Optional[QImage]:
    """The model view of ``canvas`` on white, ``width`` pixels wide; None
    when the canvas shows nothing.

    With ``height``, the figure fits inside ``width`` × ``height`` instead.
    Without it, a model so tall that the image would pass ``MAX_SIDE`` or
    ``MAX_PIXELS`` comes out narrower than ``width``. ``ratio`` is how many
    pixels of the image one of the figure takes: a letter or a vertex keeps
    its size on paper whatever the resolution. A line does not: its pen is
    in pixels of the image, so 2 pixels at 300 dpi are 0.17 mm.

    v0.1.624 (spec 012, RF-6) -- with ``scale`` (pixels of the layout per
    metre) the image is ``width`` × ``height`` whole, at that scale, with
    ``centre`` (a point of the model) or the middle of the drawing in its
    middle; what falls outside is cut."""
    scene = canvas.scene()
    # v0.1.413 (D350) -- white paper: the annotations' stored colours, not
    # the ink the dark theme gives the default one on the screen. The block
    # draws them again, so the items are read inside it.
    with canvas.on_paper():
        items = [i for i in scene.items() if i.isVisible()]
        extent = _Extent(items)
        if extent.empty:
            return None

        def page(height):
            """The scale, what is covered and the size of the page."""
            scale = extent.scale_for(
                max(width / ratio - 2.0 * MARGIN_PX, 1.0),
                None if height is None
                else max(height / ratio - 2.0 * MARGIN_PX, 1.0))
            drawn = extent.at(scale)
            page_w = drawn.width() + 2.0 * MARGIN_PX
            page_h = drawn.height() + 2.0 * MARGIN_PX
            if height is None:
                return scale, drawn, width / ratio, page_h
            return (scale, drawn, min(width / ratio, page_w),
                    min(height / ratio, page_h))

        if scale is not None:
            drawn = extent.at(scale)
            if centre is not None:
                drawn = QRectF(centre.x() * scale, -centre.y() * scale,
                               0.0, 0.0)
            page_w, page_h = width / ratio, height / ratio
        else:
            scale, drawn, page_w, page_h = page(height)
            most = min(MAX_SIDE, MAX_PIXELS // max(width, 1))
            if height is None and page_h * ratio > most:
                scale, drawn, page_w, page_h = page(most)

        image = QImage(max(1, round(page_w * ratio)),
                       max(1, round(page_h * ratio)), QImage.Format_ARGB32)
        image.setDevicePixelRatio(ratio)
        # White, not transparent: a transparent figure pasted into a report
        # shows whatever is behind it, which is rarely wanted.
        image.fill(Qt.GlobalColor.white)
        painter = QPainter(image)
        try:
            _paint_page(painter, scene, scale, drawn, page_w, page_h)
        finally:
            painter.end()
    return image


def _paint_page(painter, scene, scale: float, drawn: QRectF,
                page_w: float, page_h: float) -> None:
    """The scene at ``scale``, with the middle of ``drawn`` (in the pixels
    of ``_Extent.at``) in the middle of a page of ``page_w`` × ``page_h``."""
    # The page, in the pixels of ``_Extent.at``, and back to the model
    sheet = QRectF(drawn.center().x() - page_w / 2.0,
                   drawn.center().y() - page_h / 2.0, page_w, page_h)
    back, _ok = QTransform.fromScale(scale, -scale).inverted()
    source = back.mapRect(sheet)
    painter.setRenderHint(QPainter.Antialiasing, True)
    # y upwards, as the view's own transformation has it
    painter.translate(QPointF(0.0, page_h))
    painter.scale(1.0, -1.0)
    scene.render(painter, QRectF(0.0, 0.0, page_w, page_h), source,
                 Qt.AspectRatioMode.IgnoreAspectRatio)


# ----------------------------------------------------------------------
# v0.1.638 (D562) -- the same drawings as an SVG
def _svg(width: float, height: float, paint) -> bytes:
    """What ``paint(painter)`` draws on ``width`` × ``height`` pixels of a
    screen, as an SVG: its lines are lines, and its texts texts."""
    from PySide6.QtSvg import QSvgGenerator
    data = QBuffer()
    data.open(QIODevice.OpenModeFlag.WriteOnly)
    svg = QSvgGenerator()
    svg.setOutputDevice(data)
    svg.setResolution(int(SCREEN_DPI))
    svg.setSize(QSize(max(1, round(width)), max(1, round(height))))
    svg.setViewBox(QRectF(0.0, 0.0, width, height))
    painter = QPainter(svg)
    try:
        paint(painter)
    finally:
        painter.end()
    return bytes(data.data())


def view_svg(canvas) -> bytes:
    """The view as it is on the screen, zoom, paper and ruler included."""
    shown = canvas.viewport().rect()
    return _svg(shown.width(), shown.height(), canvas.paint_view)


def figure_svg(canvas) -> Optional[bytes]:
    """The figure of :func:`figure_image`, as an SVG; None when the canvas
    shows nothing. As wide as the view: a drawing in lines has no pixels to
    choose, only how large its texts are beside it, and that is what one
    sees."""
    width = max(float(canvas.viewport().width()), 600.0)
    scene = canvas.scene()
    with canvas.on_paper():
        extent = _Extent([i for i in scene.items() if i.isVisible()])
        if extent.empty:
            return None
        scale = extent.scale_for(width - 2.0 * MARGIN_PX, None)
        drawn = extent.at(scale)
        height = drawn.height() + 2.0 * MARGIN_PX

        def paint(painter):
            painter.fillRect(QRectF(0.0, 0.0, width, height),
                             Qt.GlobalColor.white)
            _paint_page(painter, scene, scale, drawn, width, height)
        return _svg(width, height, paint)
