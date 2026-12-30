# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""The figure holds everything and wastes nothing (v0.1.609, the review of
0.1.601-0.1.604).

Invariants of ``canvas.figure``:

* a text that fits the figure is not cut, wherever it is anchored: the scale
  was found by a few rounds that do not settle for a text near the start of
  the model;
* the width of a pen is pixels: read as metres it left the figure of a small
  model mostly blank;
* a focus object is drawn and does not set the frame;
* a figure without a height of its own is never larger than an image can be.

And of what the canvas draws: a focus line answers the pointer after zooming
out, one that cannot be read does not stop the rest of the drawing, and the
magnitude of a load that pushes sideways is not over its arrows.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

import numpy as np  # noqa: E402
from PySide6.QtCore import QPoint  # noqa: E402
from PySide6.QtGui import QImage, QTransform  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ogr_core.geometry.focus import FocusKind, FocusObject  # noqa: E402


def _view(change=None, box=None):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.project.demo import build_demo_project
    from ogr_gui.canvas.canvas_view import CanvasView
    QApplication.instance() or QApplication([])
    p = build_demo_project()
    if box is not None:
        w, h = box
        p.boundaries[:] = [Boundary(btype=BoundaryType.EXTERNAL,
                                    polyline=Polyline(vertices=[
                                        Vertex(0, 0), Vertex(w, 0),
                                        Vertex(w, h), Vertex(0, h)],
                                        closed=True))]
        p.settings.search.surface_type = "non_circular"
    if change is not None:
        change(p)
    view = CanvasView()
    view.resize(900, 600)
    view.show()
    view.set_project(p)
    return view


def _ink(image: QImage) -> tuple:
    """The first and last column and row with anything drawn."""
    image = image.convertToFormat(QImage.Format_RGB32)
    a = np.frombuffer(image.constBits(), dtype=np.uint8).reshape(
        image.height(), image.bytesPerLine())[:, :image.width() * 4]
    drawn = (a.reshape(image.height(), image.width(), 4)[:, :, :3]
             < 245).any(axis=2)
    xs = np.where(drawn.any(axis=0))[0]
    ys = np.where(drawn.any(axis=1))[0]
    return int(xs[0]), int(xs[-1]), int(ys[0]), int(ys[-1])


class TestTheFigureHoldsEverything:

    def test_a_text_anchored_anywhere_is_not_cut(self):
        from ogr_core.annotations import Annotation, AnnotationKind
        from ogr_gui.canvas.figure import MARGIN_PX, figure_image
        for x in (2.0, 10.0, 15.0, 20.0, 49.0):
            view = _view(lambda p: p.annotations.add(Annotation(
                kind=AnnotationKind.TEXT, points=[(x, -3.0)],
                text="A text of some length under the slope")))
            try:
                alone = max(
                    i.boundingRect().width() for i in view.scene().items()
                    if i.flags() & i.GraphicsItemFlag.
                    ItemIgnoresTransformations)
                assert alone > 150.0, alone
                # room for the text and little more
                image = figure_image(view, int(alone * 1.25))
                left, right, _t, _b = _ink(image)
                edge = MARGIN_PX - 3
                assert left >= edge, (x, left)
                assert right <= image.width() - 1 - edge, (
                    x, right, image.width())
            finally:
                view.close()

    def test_the_pens_of_a_small_model_are_not_metres(self):
        """A box of 1.2 m with a surcharge: its drawing reaches both sides
        of the figure."""
        from ogr_core.geometry import Vertex
        from ogr_core.loads import DistributedLoad
        from ogr_gui.canvas.figure import figure_image

        def surcharge(p):
            p.distributed_loads.append(DistributedLoad(
                start=Vertex(0.2, 1.0), end=Vertex(0.8, 1.0),
                magnitude_1=20.0))
        view = _view(surcharge, box=(1.2, 1.0))
        try:
            image = figure_image(view, 1000)
            left, right, _t, _b = _ink(image)
            assert right - left > 0.95 * image.width(), (left, right)
        finally:
            view.close()

    def test_a_focus_object_does_not_set_the_frame(self):
        from ogr_gui.canvas.figure import figure_image
        view = _view(lambda p: p.focus_objects.append(FocusObject(
            kind=FocusKind.LINE, points=[(-1000, 6), (1000, 6)])))
        plain = _view()
        try:
            image, usual = figure_image(view, 700), figure_image(plain, 700)
            assert image.size() == usual.size()
            assert image != usual       # and it is drawn
        finally:
            view.close()
            plain.close()

    def test_a_column_is_an_image_that_can_be(self):
        from ogr_gui.canvas import figure
        kept = figure.MAX_PIXELS
        view = _view(box=(1.0, 100.0))
        try:
            # a small ceiling: the real one is 600 MB
            figure.MAX_PIXELS = 1_000_000
            image = figure.figure_image(view, 500)
            assert image.width() < 500
            assert 1900 < image.height() <= 2000, image.height()
        finally:
            figure.MAX_PIXELS = kept
            view.close()


class TestWhatTheCanvasDraws:

    def test_a_focus_line_is_found_after_zooming_out(self):
        from ogr_gui.canvas.graphics_items import FocusItem
        view = _view(lambda p: p.focus_objects.append(FocusObject(
            kind=FocusKind.LINE, points=[(10, 6), (40, 6)])))

        def reach():
            at = view.mapFromScene(25.0, 6.0)
            return [d for d in range(-6, 7) if any(
                isinstance(i, FocusItem)
                for i in view.items(at + QPoint(0, d)))]
        try:
            view.zoom_all()
            usual = reach()
            assert len(usual) >= 6, usual
            view.zoom_by(20.0)
            view.refresh_scene()
            reach()                 # Qt keeps the rectangle it asks for here
            view.zoom_all()
            assert reach() == usual, (reach(), usual)
        finally:
            view.close()

    def test_one_that_cannot_be_read_does_not_stop_the_drawing(self):
        bad = [FocusObject(kind=FocusKind.LINE, points=[(1, 2, 3), (4, 5, 6)]),
               FocusObject(kind=FocusKind.POINT, points=[(1,)]),
               FocusObject(kind="line", points=[(1, 2), (3, 4)])]
        bare = _view(lambda p: None)
        whole = len(bare.scene().items())
        bare.close()
        for focus in bad:
            view = _view(lambda p: p.focus_objects.append(focus))
            try:
                assert view._focus_items == []
                # v0.1.642 -- as many as without it, and not "over 100":
                # the grid of centres is one item now
                assert len(view.scene().items()) == whole > 5
            finally:
                view.close()

    def test_the_magnitude_of_a_sideways_load_is_off_its_arrows(self):
        from ogr_core.geometry import Vertex
        from ogr_core.loads import DistributedLoad
        from ogr_gui.canvas.graphics_items import DistributedLoadItem
        load = DistributedLoad(start=Vertex(0, 5), end=Vertex(0, 15),
                               magnitude_1=20.0)
        load.direction_vector = lambda: (1.0, 0.0)
        QApplication.instance() or QApplication([])
        item = DistributedLoadItem(load)
        item._arrow = 2.0
        text = item.magnitude_rect(QTransform.fromScale(10.0, -10.0))
        assert text.right() <= -2.0 * 10.0, text
