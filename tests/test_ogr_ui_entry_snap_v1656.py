# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""The snap engine, the status bar and the number boxes of ``ogr_ui``, as
this program uses them (v0.1.656, spec 014, step 3).

Invariants:

* The shapes the canvas keeps are the ones of the model as it is NOW, after
  any edit too: the answer is the one of the engine given new ones, made for
  that move. And an untouched boundary keeps its shape, which is what makes
  a move over a large model cheap (v0.1.659, with ``ogr-gui`` 0.2.14).
* A typed ``@dx, dy`` or ``@distance<angle`` is measured from the last point
  placed, which the status bar knows at every moment of a drawing.
* A table that takes numbers out of a project opens with any number the
  project holds.
"""
from __future__ import annotations

import copy
import math
import os
import random
from contextlib import contextmanager

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPointF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ogr_core.geometry import (Boundary, BoundaryType, Polyline,  # noqa: E402
                               Vertex)
from ogr_core.project import Project  # noqa: E402
from ogr_gui.canvas import ToolMode  # noqa: E402
from ogr_gui.canvas.snap_shapes import BoundaryShapes  # noqa: E402
from ogr_ui.canvas.snap_engine import (SnapEngine, SnapKind,  # noqa: E402
                                       SnapPoint, SnapSettings, SnapShape)


def _line(points, btype=BoundaryType.MATERIAL, closed=False):
    return Boundary(polyline=Polyline([Vertex(x, y) for x, y in points],
                                      closed), btype=btype)


def _model():
    """Boundaries longer than a part of the engine (64), closed and open, one of
    a single vertex and one of none."""
    ring = [(50 + 40 * math.cos(2 * math.pi * k / 150),
             50 + 40 * math.sin(2 * math.pi * k / 150)) for k in range(150)]
    wave = [(k * 0.5, 50 + 6 * math.sin(k / 7)) for k in range(200)]
    return [_line(ring, BoundaryType.EXTERNAL, closed=True), _line(wave),
            _line([(5, 5), (95, 60)]), _line([(20, 20)]), _line([])]


def _whole(boundaries):
    return [SnapShape.polyline(b.polyline.vertices, b.polyline.closed)
            for b in boundaries]


def _answer(r):
    return ((float(r.point.x), float(r.point.y)), r.kind, r.ortho_active,
            [tuple((p.x, p.y) for p in line) for line in r.extension_lines])


class TestTheShapesKept:

    def _compare(self, boundaries, shapes, rnd, times):
        seen = set()
        corners = [v for b in boundaries for v in b.polyline.vertices]
        for k in range(times):
            s = SnapSettings(snap=k % 8 != 7, ortho=bool(k & 1),
                             osnap=bool(k & 2))
            ppu = (3.0, 20.0)[k % 3 == 0]
            v = rnd.choice(corners)
            cursor = (SnapPoint(v.x + rnd.gauss(0, 9 / ppu),
                                v.y + rnd.gauss(0, 9 / ppu)) if k % 5 else
                      SnapPoint(rnd.uniform(0, 100), rnd.uniform(0, 100)))
            engine = SnapEngine(s)
            engine.set_reference(None if k % 7 == 0 else SnapPoint(
                rnd.uniform(0, 100), rnd.uniform(0, 100)))
            a = _answer(engine.resolve(cursor, shapes.of(boundaries), ppu))
            b = _answer(engine.resolve(cursor, _whole(boundaries), ppu))
            assert a == b, (k, cursor, a, b)
            seen.add(a[1])
        return seen

    def test_the_same_answer_as_with_new_ones(self):
        seen = self._compare(_model(), BoundaryShapes(), random.Random(1),
                             400)
        assert {SnapKind.VERTEX, SnapKind.LINE, SnapKind.EXTENSION,
                SnapKind.ORTHO_H, SnapKind.ORTHO_V} <= seen, seen

    def test_and_after_every_way_of_editing(self):
        """The same object all along: what it kept must not outlive an edit,
        and nobody tells it of one."""
        boundaries, shapes, rnd = _model(), BoundaryShapes(), random.Random(2)
        self._compare(boundaries, shapes, rnd, 10)
        before = boundaries[0]

        def moved():
            new = copy.deepcopy(before)
            new.polyline.vertices[70] = Vertex(11.0, 12.0)
            boundaries[0] = new

        edits = [
            moved,                                          # a drag
            lambda: boundaries.__setitem__(0, before),      # its undo
            lambda: boundaries[1].polyline.vertices.__setitem__(
                130, Vertex(70.0, 30.0)),                   # in place
            lambda: boundaries[1].polyline.vertices.insert(
                3, Vertex(1.0, 40.0)),
            lambda: setattr(boundaries[1].polyline, "closed", True),
            lambda: boundaries.pop(0),
            lambda: boundaries.insert(0, _line([(0, 90), (90, 90)])),
        ]
        for edit in edits:
            edit()
            self._compare(boundaries, shapes, rnd, 30)

    def test_ortho_reaches_a_crossing_far_from_the_cursor(self):
        """The cursor is on a ground line and the last point is 50 m up: the
        horizontal through it meets a wall just above the cursor, 50 m
        away."""
        boundaries = [_line([(-90, 0), (90, 0)]),
                      _line([(10.2, 40), (10.2, 60)])]
        s, cursor = SnapSettings(ortho=True), SnapPoint(10.0, 0.1)
        engine = SnapEngine(s)
        engine.set_reference(SnapPoint(-80.0, 50.0))
        shapes = BoundaryShapes()
        for _move in range(3):          # whole the first time, then in parts
            r = engine.resolve(cursor, shapes.of(boundaries), 20.0)
            assert (r.kind, r.point.x, r.point.y) == (
                SnapKind.LINE, 10.2, 50.0)

    def test_an_untouched_boundary_keeps_its_shape(self):
        """What makes a mouse move cheap, without a clock: the engine
        measures a shape whole the first time it is given it. An edit
        changes the shape of its boundary and of no other."""
        boundaries, shapes = _model(), BoundaryShapes()
        first = shapes.of(boundaries)
        again = shapes.of(list(boundaries))
        assert all(a is b for a, b in zip(first, again, strict=True))
        boundaries[1].polyline.vertices[3] = Vertex(1.0, 40.0)
        last = shapes.of(boundaries)
        assert [a is b for a, b in zip(first, last, strict=True)] == [
            True, False, True, True, True]


@contextmanager
def _window():
    from ogr_gui.main_window import MainWindow
    QApplication.instance() or QApplication([])
    w = MainWindow()
    try:
        yield w
    finally:
        w._dirty = False
        w.close()


def _typed(w, text):
    """``text`` written in the box of the status bar, and Enter."""
    box = w.ogr_status.coord_input
    box.setText(text)
    QTest.keyClick(box, Qt.Key.Key_Return)


class TestATypedPoint:

    def test_relative_and_polar_from_the_last_vertex(self):
        with _window() as w:
            c = w.canvas
            c.set_tool_mode(ToolMode.DRAW_MATERIAL)
            _typed(w, "@1, 1")                    # nothing to measure from
            assert c._draw_points == []
            assert w.ogr_status.coord_input.text() == "@1, 1"
            assert w.ogr_status.currentMessage()
            _typed(w, "10, 20")
            _typed(w, "@5, 0")
            _typed(w, "@5<90")
            assert c._draw_points == [(10.0, 20.0), (15.0, 20.0),
                                      (15.0, 25.0)]
            c._undo_last_point()
            _typed(w, "@0, -2.5")
            assert c._draw_points[-1] == (15.0, 17.5)

    def test_a_semicolon_says_why_it_is_not_a_point(self):
        with _window() as w:
            c = w.canvas
            c.set_tool_mode(ToolMode.DRAW_MATERIAL)
            _typed(w, "1.5;2.5")
            assert c._draw_points == []
            assert "1.5, 2.5" in w.ogr_status.currentMessage()
            _typed(w, "1.5 2.5")
            assert c._draw_points == [(1.5, 2.5)]

    def test_the_bar_knows_the_last_point_at_every_moment(self):
        with _window() as w:
            c, bar = w.canvas, w.ogr_status.coord_input

            def same():
                now = (c._draw_points[-1] if c._draw_points
                       and c.tool_mode.collects_points else None)
                assert bar.reference() == now, (bar.reference(), now)
                return now

            def draw(mode, *points):
                c.set_tool_mode(mode)
                same()
                for x, y in points:
                    c.add_manual_point(x, y)
                    same()

            square = [(0.0, 0.0), (30.0, 0.0), (30.0, 20.0), (0.0, 20.0)]
            draw(ToolMode.DRAW_EXTERNAL, *square)
            assert same() == (0.0, 20.0)
            c.refresh_scene()                     # an edit of an agent
            assert same() == (0.0, 20.0)
            c._finish_drawing(force_close=True)
            assert len(w.project.boundaries) == 1 and same() is None
            draw(ToolMode.DRAW_MATERIAL, (0.0, 5.0), (30.0, 6.0))
            c._undo_last_point()
            assert same() == (0.0, 5.0)
            c._cancel_drawing()
            assert same() is None
            draw(ToolMode.DRAW_ANN_LINE, (1.0, 1.0))
            c.set_tool_mode(ToolMode.SELECT)
            assert same() is None
            draw(ToolMode.DRAW_ANN_POLYLINE, (1.0, 1.0), (2.0, 2.0))
            c._finish_drawing()
            assert same() is None
            draw(ToolMode.DRAW_USER_SURFACE, (1.0, 20.0), (9.0, 5.0),
                 (29.0, 20.0))
            c._finish_drawing()
            assert same() is None
            # the modes that keep a click but take no typed point
            c.set_tool_mode(ToolMode.MEASURE)
            c._draw_points.append((3.0, 3.0))
            c._update_draw_preview()
            assert bar.reference() is None
            c.set_tool_mode(ToolMode.DRAW_MATERIAL)
            c.add_manual_point(4.0, 4.0)
            c.set_project(Project())
            assert same() is None

    def test_the_narrowest_window_fits_half_a_screen(self):
        """The box as wide as its three notations took the minimum of the
        window from 861 to 1043 pixels."""
        with _window() as w:
            box = w.ogr_status.coord_input
            fixed = box.sizeHint().width()
            w.show()
            w.resize(1900, 700)
            QApplication.processEvents()
            assert box.width() == fixed
            w.resize(w.minimumSizeHint().width(), 700)
            QApplication.processEvents()
            assert box.width() < fixed


class TestTheCanvasSnapsWithIt:

    def test_to_a_vertex_moved_and_put_back(self):
        from ogr_gui.canvas import CanvasView
        QApplication.instance() or QApplication([])
        p = Project()
        p.boundaries.append(_line([(0, 0), (40, 0), (40, 20), (0, 20)],
                                  BoundaryType.EXTERNAL, closed=True))
        c = CanvasView()
        c.set_project(p)
        c.resetTransform()
        c.scale(20, -20)
        c.set_tool_mode(ToolMode.DRAW_MATERIAL)

        def at(x, y):
            q, r = c._snap_point(QPointF(x, y))
            return (q.x(), q.y()), r.kind

        # 12 px are 0.6 m
        assert at(40.2, 19.9) == ((40.0, 20.0), SnapKind.VERTEX)
        old = p.boundaries[0]
        new = copy.deepcopy(old)
        new.polyline.vertices[2] = Vertex(33.3, 14.4)
        p.boundaries[0] = new                     # no event: nobody says so
        assert at(40.2, 19.9)[1] != SnapKind.VERTEX
        assert at(33.5, 14.3) == ((33.3, 14.4), SnapKind.VERTEX)
        p.boundaries[0] = old
        assert at(40.2, 19.9) == ((40.0, 20.0), SnapKind.VERTEX)
        c.detach_project()


class TestTheTablesOfAProject:

    def test_untouched_they_change_nothing(self):
        from ogr_gui.dialogs.boundary_dialogs import EditCoordinatesDialog
        QApplication.instance() or QApplication([])
        b = _line([(1 / 3, 4171234.56789), (2 / 3, 1e-7), (7.0, 8.0)])
        dlg = EditCoordinatesDialog(b)
        dlg._accept()
        assert dlg.result_boundary().polyline.vertices == b.polyline.vertices

    def test_a_number_that_is_not_finite_does_not_shut_the_dialog(self):
        from ogr_gui.dialogs.boundary_dialogs import EditCoordinatesDialog
        QApplication.instance() or QApplication([])
        b = _line([(0.0, 0.0), (1.0, math.nan), (2.0, 0.0)])
        dlg = EditCoordinatesDialog(b)
        assert dlg.table.item(1, 1).text() == "nan"
        dlg.table.item(1, 1).setText("3.5")
        dlg._accept()
        assert dlg.result_boundary().polyline.vertices[1] == Vertex(1.0, 3.5)
