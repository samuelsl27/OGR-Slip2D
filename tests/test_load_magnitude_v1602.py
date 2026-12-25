# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""The magnitude of a load is written beside the load (v0.1.602, D518).

Invariant: at any zoom and after any pan, the magnitude of a distributed or
a line load is next to it. The point was mapped to the screen after the
painter's transformation had been reset, so its metres were read as pixels
and the text sat in the corner of the view.

Read from a capture of the view: the orange of the loads, which nothing else
on this canvas has, in a box beside the load and in the corner.

The size is read as INK, how much orange there is, and not as a count of
orange pixels: a zoom moves the text by a fraction of a pixel, the smoothing
of its edges changes, and the pixels over a threshold went from 43 to 71 on
the Linux of the CI with the same text at the same size (2026-12-24). On the
Windows of the desk the offscreen platform has no fonts and Qt paints boxes,
so the count never moved there.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QPointF, QRectF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_VIEW: list = []


def _view(distributed=(), line=()):
    """The demo slope with these loads, on one shown view for the file."""
    from ogr_core.project.demo import build_demo_project
    from ogr_gui.canvas.canvas_view import CanvasView
    QApplication.instance() or QApplication([])
    if not _VIEW:
        view = CanvasView()
        view.resize(900, 600)
        view.show()
        _VIEW.append(view)
    view = _VIEW[0]
    p = build_demo_project()
    p.distributed_loads.extend(distributed)
    p.line_loads.extend(line)
    view.set_project(p)
    QApplication.processEvents()
    return view


def _orange(view, rect: QRectF) -> int:
    """How many pixels of ``rect`` have the colour of the loads."""
    image = view.viewport().grab().toImage()
    r = rect.toAlignedRect().intersected(image.rect())
    n = 0
    for x in range(r.left(), r.right() + 1):
        for y in range(r.top(), r.bottom() + 1):
            c = image.pixelColor(x, y)
            n += (c.red() > 180 and 50 < c.green() < 130 and c.blue() < 60)
    return n


def _ink(view, rect: QRectF) -> float:
    """How much of the colour of the loads (#d35400) ``rect`` has, in pixels:
    a smoothed one counts for the part of it that is covered, so it does not
    depend on where the text falls between pixels."""
    image = view.viewport().grab().toImage()
    r = rect.toAlignedRect()
    assert image.rect().contains(r), r
    total = 0.0
    for x in range(r.left(), r.right() + 1):
        for y in range(r.top(), r.bottom() + 1):
            c = image.pixelColor(x, y)
            total += min(1.0, max(0.0, (c.red() - c.blue()) / 211.0))
    return total


def _distributed(orientation=None, y=25.0, x0=2.0, x1=22.0):
    from ogr_core.geometry import Vertex
    from ogr_core.loads import DistributedLoad
    load = DistributedLoad(start=Vertex(x0, y), end=Vertex(x1, y),
                           magnitude_1=20.0)
    if orientation is not None:
        load.orientation = orientation
    return load


def _beside_distributed(view, load) -> QRectF:
    """Where its magnitude goes: over the tails of the arrows, which are
    8 % of the load long, by the middle of the load."""
    mid = 0.5 * (load.start.x + load.end.x)
    tail = view.viewportTransform().map(QPointF(
        mid, load.start.y + 0.08 * (load.end.x - load.start.x)))
    return QRectF(tail.x() + 4, tail.y() - 20, 60, 17)


CORNER = QRectF(0, 0, 90, 32)

#: (zoom over the view before, model point at the centre): as opened, nearer,
#: and panned at that zoom.
_VIEWS = ((1.0, None), (1.5, (15.0, 24.0)), (1.0, (10.0, 20.0)))


def _look(view, zoom, centre) -> None:
    view.scale(zoom, zoom)
    if centre is not None:
        view.centerOn(*centre)
    QApplication.processEvents()


class TestTheMagnitudeIsBesideItsLoad:

    def test_a_distributed_load_at_several_views(self):
        load = _distributed()
        view = _view(distributed=[load])
        for zoom, centre in _VIEWS:
            _look(view, zoom, centre)
            box = _beside_distributed(view, load)
            assert view.viewport().rect().contains(box.toAlignedRect()), box
            assert _orange(view, box) > 20, box
            assert _orange(view, CORNER) == 0

    def test_a_line_load(self):
        from ogr_core.geometry import Vertex
        from ogr_core.loads import LineLoad
        load = LineLoad(point=Vertex(20.0, 25.0), magnitude=50.0)
        view = _view(line=[load])
        for zoom, centre in _VIEWS:
            _look(view, zoom, centre)
            at = view.viewportTransform().map(QPointF(20.0, 25.0))
            # clear of the arrow, which ends at the point itself
            box = QRectF(at.x() + 14, at.y() - 14, 50, 13)
            assert view.viewport().rect().contains(box.toAlignedRect()), box
            assert _orange(view, box) > 20, box
            assert _orange(view, CORNER) == 0

    #: The two zooms at which the size is read.
    ZOOMS = (1.0, 1.6)

    def _inks(self, view, load, font=None) -> list:
        """The ink of the magnitude at each zoom; ``font(zoom)``, when given,
        stands for the one of the program."""
        from ogr_gui.canvas import graphics_items as items
        original = items._magnitude_font
        inks = []
        try:
            for factor in self.ZOOMS:
                if font is not None:
                    items._magnitude_font = lambda f=factor: font(original, f)
                view.scale(factor, factor)
                view.centerOn(12.0, 25.0)
                QApplication.processEvents()
                beside = _beside_distributed(view, load)
                # as wide and as high as the text would be if it did grow
                inks.append(_ink(view, QRectF(
                    beside.x(), beside.bottom() - 34, 120, 34)))
        finally:
            items._magnitude_font = original
        return inks

    def test_its_size_does_not_follow_the_zoom(self):
        """What the reset of the transformation is for."""
        load = _distributed()
        small, large = self._inks(_view(distributed=[load]), load)
        assert small > 40, small
        assert abs(small - large) < 0.1 * small, (small, large)

    def test_a_size_that_follows_it_is_seen(self):
        """The control of the test above: with the text growing by the zoom,
        the same reading says so, with fonts and without."""
        def growing(original, factor):
            font = original()
            font.setPointSizeF(font.pointSizeF() * factor)
            return font

        load = _distributed()
        small, large = self._inks(_view(distributed=[load]), load, growing)
        assert large > 1.2 * small, (small, large)
