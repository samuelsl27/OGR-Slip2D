# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.642–0.1.643 (D577, D579) — the crosses of the search grid and the
triangles of the slope limits and of the pressure grid measure pixels.

WHAT INVARIANT THIS PROTECTS.

The code said 8 and 10 pixels. In a slope of 5 m they measured 122 and 97,
and eight times that after zooming in: the size was turned into metres when
the scene was drawn, which a zoom does not do again, and had a least value
in metres, so drawing again did not mend it either.

1. **The same width on the screen** in models of 5, 50 and 500 m, whatever
   the zoom and whether the scene was drawn again. Measured on the IMAGE, as
   the pixels that change when the mark is taken out: the attribute of an
   item is not what is seen.
2. **On its place:** the cross around its centre, the triangle over the
   ground with its apex on the limit.
3. **The same view, the same drawing,** whatever the way to it.
4. **Crosses never join:** a dense grid shrinks them, down to points.
5. **The triangle of a known pressure** (D579) was 1.6 m wide: 195 pixels
   in a slope of 5 m, 2.5 in one of 500 m. It contains its point, and the
   number is beside it.
"""
from __future__ import annotations

import contextlib
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

import numpy as np  # noqa: E402
from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtGui import QImage  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

_GROUND = [(0, 0), (50, 0), (50, 15), (35, 15), (25, 25), (0, 25)]
#: The z of each kind of mark on the scene.
_CROSS, _LIMIT, _PRESSURE = 2, 12, 18


def _model(p, k: float, intervals: int = 2) -> None:
    """The slope of the demo, ``k`` times as large, with a grid of centres
    of ``intervals`` a side and a limit on each side of the slope."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.hydraulic.water_pressure_grid import WaterPressureGrid
    p.boundaries[:] = [Boundary(polyline=Polyline(
        vertices=[Vertex(x * k, y * k) for x, y in _GROUND]),
        btype=BoundaryType.EXTERNAL)]
    s = p.settings.search
    s.grid_x_min, s.grid_x_max = 25 * k, 45 * k
    s.grid_y_min, s.grid_y_max = 27 * k, 47 * k
    s.grid_nx = s.grid_ny = intervals
    s.slope_limit_left, s.slope_limit_right = 10 * k, 40 * k
    p.water_pressure_grid = WaterPressureGrid(points=[
        (15 * k, 10 * k, 20.0), (25 * k, 10 * k, 40.0)])


@contextlib.contextmanager
def _canvas(k: float = 1.0, intervals: int = 2):
    from ogr_core.project.demo import build_demo_project
    from ogr_gui.canvas.canvas_view import CanvasView
    QApplication.instance() or QApplication([])
    view = CanvasView()
    try:
        project = build_demo_project()
        _model(project, k, intervals)
        view.project = project
        view.resize(1200, 800)
        view.show()
        QApplication.processEvents()
        view.refresh_scene()
        view.zoom_all()
        yield view
    finally:
        view.close()
        view.deleteLater()


def _pixels(view) -> np.ndarray:
    QApplication.processEvents()
    image = view.viewport().grab().toImage().convertToFormat(
        QImage.Format.Format_RGB32)
    data = np.frombuffer(image.constBits(), dtype=np.uint32)
    return data.reshape(image.height(), image.width()).copy()


def _seen(view, z: int, at) -> tuple:
    """``(left, right, top, bottom)`` of the mark on the model point ``at``
    around that point, in pixels, by what changes without the marks."""
    view.centerOn(QPointF(*at))
    marks = [i for i in view.scene().items() if i.zValue() == z]
    assert marks
    drawn = _pixels(view)
    for item in marks:
        item.setVisible(False)
    changed = drawn != _pixels(view)
    for item in marks:
        item.setVisible(True)
    q = view.mapFromScene(QPointF(*at))
    # its own surroundings: the next mark is farther than that
    x0, y0 = max(0, q.x() - 25), max(0, q.y() - 25)
    rows, cols = np.nonzero(changed[y0:q.y() + 26, x0:q.x() + 26])
    assert rows.size, "no mark on its point"
    return (cols.min() + x0 - q.x(), cols.max() + x0 - q.x(),
            rows.min() + y0 - q.y(), rows.max() + y0 - q.y())


class TestTheSizeIsInPixels:

    def test_at_any_size_of_model_and_any_zoom(self):
        for k in (0.1, 1.0, 10.0):
            for zoom in (1.0, 8.0, 0.4):
                for redrawn in (False, True):
                    with _canvas(k) as view:
                        view.zoom_by(zoom)
                        if redrawn:
                            view.refresh_scene()
                        case = (k, zoom, redrawn)
                        # the middle centre, far from the frame of the grid
                        l, r, t, b = _seen(view, _CROSS, (35 * k, 37 * k))
                        assert 8 <= r - l + 1 <= 10, (case, l, r)
                        assert 8 <= b - t + 1 <= 10, (case, t, b)
                        assert abs(l + r) <= 2 and abs(t + b) <= 2, case
                        # the left limit, on the crest at y = 25
                        l, r, t, b = _seen(view, _LIMIT, (10 * k, 25 * k))
                        assert 10 <= r - l + 1 <= 13, (case, l, r)
                        assert abs(l + r) <= 2, case
                        # over the ground, its apex on it
                        assert -13 <= t <= -10 and -1 <= b <= 2, (case, t, b)

    def test_the_same_view_by_two_ways_is_the_same_drawing(self):
        with _canvas() as view:
            first = _pixels(view)
            view.zoom_by(0.25)
            view.refresh_scene()
            view.zoom_all()
            assert np.array_equal(first, _pixels(view))


class TestAKnownPressure:

    def test_its_triangle_at_any_size_of_model_and_any_zoom(self):
        for k in (0.1, 1.0, 10.0):
            for zoom in (1.0, 8.0, 0.4):
                with _canvas(k) as view:
                    view.display_options.show_water_pressure_grid = False
                    view.refresh_scene()
                    view.zoom_by(zoom)
                    l, r, t, b = _seen(view, _PRESSURE, (15 * k, 10 * k))
                    case = (k, zoom, l, r, t, b)
                    assert 10 <= r - l + 1 <= 13, case
                    assert 7 <= b - t + 1 <= 11, case
                    # its point is inside, and it points down
                    assert l < 0 < r and t < 0 < b and -t > b, case

    def test_its_number_is_beside_it(self):
        from PySide6.QtWidgets import (QGraphicsPolygonItem,
                                       QGraphicsSimpleTextItem)
        with _canvas(0.1) as view:
            def boxes(kind):
                to = view.viewportTransform()
                return sorted((i.deviceTransform(to).mapRect(
                    i.boundingRect()) for i in view.scene().items()
                    if isinstance(i, kind) and i.zValue() == _PRESSURE),
                    key=lambda r: r.left())
            marks = boxes(QGraphicsPolygonItem)
            texts = boxes(QGraphicsSimpleTextItem)
            assert len(marks) == len(texts) == 2
            for mark, text in zip(marks, texts):
                assert not mark.intersects(text), (mark, text)
                assert 0.0 <= text.left() - mark.right() < 6.0


class TestADenseGrid:

    def test_two_pixels_are_left_between_crosses(self):
        from ogr_gui.canvas.screen_marks import CROSS_PX
        with _canvas(intervals=60) as view:
            item, = [i for i in view.scene().items() if i.zValue() == _CROSS]
            assert len(item.centres) == 61 * 61
            pitch = 20.0 / 60
            for scale in (1.0, 3.0, 9.0, 20.0, 29.0, 200.0):
                half = item.half_width(scale)
                assert 0.0 <= half <= CROSS_PX
                assert half == 0.0 or pitch * scale - 2 * half >= 2.0 - 1e-9
            assert item.half_width(200.0) == CROSS_PX

    def test_they_are_seen_apart_and_down_to_points(self):
        for zoom in (1.0, 0.5):
            with _canvas(intervals=60) as view:
                view.zoom_by(zoom)
                marks = [i for i in view.scene().items()
                         if i.zValue() == _CROSS]
                view.centerOn(35.0, 37.0)
                drawn = _pixels(view)
                marks[0].setVisible(False)
                changed = drawn != _pixels(view)
                a = view.mapFromScene(QPointF(30.0, 42.0))
                b = view.mapFromScene(QPointF(40.0, 32.0))
                part = changed[a.y():b.y(), a.x():b.x()]
                assert 0.05 < part.mean() < 0.9, (zoom, part.mean())

    def test_a_grid_of_one_column_keeps_its_crosses(self):
        with _canvas() as view:
            s = view.project.settings.search
            s.grid_x_min = s.grid_x_max = 35.0
            view.refresh_scene()
            item, = [i for i in view.scene().items() if i.zValue() == _CROSS]
            assert item.half_width(100.0) == 4.0


class TestWhatDoesNotChange:

    def test_the_tip_of_a_limit_and_nothing_to_click_on_a_cross(self):
        with _canvas() as view:
            tips = sorted(i.toolTip() for i in view.scene().items()
                          if i.zValue() == _LIMIT)
            assert len(tips) == 2
            assert "10.0000" in tips[0] and "40.0000" in tips[1]
            crosses, = [i for i in view.scene().items()
                        if i.zValue() == _CROSS]
            at = view.mapFromScene(QPointF(35.0, 37.0))
            assert crosses not in view.items(at)

    def test_the_figure_and_the_svg_carry_them(self):
        """On paper too: the arms of a cross in the colour of the grid, at
        the scale of the figure."""
        from ogr_gui.canvas.figure import figure_image, figure_svg
        with _canvas() as view:
            image = figure_image(view, 1200)
            crosses, = [i for i in view.scene().items()
                        if i.zValue() == _CROSS]
            whole = figure_svg(view)
            crosses.setVisible(False)
            without = figure_image(view, 1200)
            assert image.size() == without.size()
            assert image != without
            assert len(figure_svg(view)) < len(whole)
