# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""A focus object is seen where it narrows the search (v0.1.604, D514).

Invariants:

* one item per focus object, at its points, on any canvas that shows the
  project (the main window's and Interpret's);
* what is drawn is what filters: the circle of a point and the band of a
  tangent have the tolerance ``FocusObject.accepts_circle`` uses, so a slip
  circle through the edge of what is drawn is at the limit of being taken;
* a disabled one looks different, and one the engine does not read, or with
  a coordinate that is not a number, does not break the drawing;
* adding, disabling and deleting one shows, from the menu and from an agent.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from ogr_core.geometry.focus import FocusKind, FocusObject  # noqa: E402

_POINTS = {FocusKind.WINDOW: [(20, 12), (30, 12), (30, 18), (20, 18)],
           FocusKind.LINE: [(20, 5), (30, 9)],
           FocusKind.POINT: [(30, 18)],
           FocusKind.TANGENT: [(10, 6), (40, 6)]}


def _focus(kind, **kw):
    return FocusObject(kind=kind, points=list(_POINTS[kind]), **kw)


def _view(objects):
    from ogr_core.project.demo import build_demo_project
    from ogr_gui.canvas.canvas_view import CanvasView
    QApplication.instance() or QApplication([])
    p = build_demo_project()
    p.focus_objects.extend(objects)
    view = CanvasView()
    view.resize(900, 600)
    view.show()
    view.set_project(p)
    return view


def _drawn(view) -> list:
    from ogr_gui.canvas.graphics_items import FocusItem
    return [i for i in view.scene().items() if isinstance(i, FocusItem)]


class TestEachObjectIsDrawn:

    def test_one_item_per_object_at_its_points(self):
        view = _view([_focus(k) for k in FocusKind])
        try:
            items = {i.focus.kind: i for i in _drawn(view)}
            assert set(items) == set(FocusKind)
            for kind, item in items.items():
                xs, ys = zip(*_POINTS[kind])
                r = item.path().boundingRect()
                assert abs(r.center().x() - (min(xs) + max(xs)) / 2) < 1e-9
                assert abs(r.center().y() - (min(ys) + max(ys)) / 2) < 1e-9
                assert item.toolTip()
        finally:
            view.close()

    def test_what_is_drawn_is_what_filters(self):
        tol = 0.7
        point = _focus(FocusKind.POINT, tolerance=tol)
        tangent = _focus(FocusKind.TANGENT, tolerance=tol)
        view = _view([point, tangent])
        try:
            items = {i.focus.kind: i for i in _drawn(view)}
            # a circle centred on the vertical of the point, whose bottom
            # touches the drawn circle, is at the limit
            r = items[FocusKind.POINT].path().boundingRect()
            for edge, sense in ((r.top(), -1.0), (r.bottom(), 1.0)):
                cy = 50.0
                assert point.accepts_circle(30.0, cy, cy - edge + sense * 1e-6)
                assert not point.accepts_circle(30.0, cy,
                                                cy - edge - sense * 1e-6)
            band = items[FocusKind.TANGENT]._zone.boundingRect()
            for edge, sense in ((band.top(), -1.0), (band.bottom(), 1.0)):
                assert tangent.accepts_circle(25.0, 40.0,
                                              40.0 - edge + sense * 1e-6)
                assert not tangent.accepts_circle(25.0, 40.0,
                                                  40.0 - edge - sense * 1e-6)
        finally:
            view.close()

    def test_a_disabled_one_looks_different(self):
        for kind in FocusKind:
            view = _view([_focus(kind), _focus(kind, enabled=False)])
            try:
                on, off = sorted(_drawn(view),
                                 key=lambda i: not i.focus.enabled)
                assert on.pen().color() != off.pen().color()
                assert on.pen().style() != off.pen().style()
                assert on.toolTip() != off.toolTip()
            finally:
                view.close()

    def test_one_that_cannot_be_drawn_is_left_out(self):
        bad = FocusObject(kind=FocusKind.LINE, points=[(1.0, 2.0)])
        nan = FocusObject(kind=FocusKind.POINT, points=[(math.nan, 2.0)])
        view = _view([bad, nan, _focus(FocusKind.LINE)])
        try:
            assert len(_drawn(view)) == 1
            assert view.scene().items()
        finally:
            view.close()

    def test_the_inside_of_a_window_is_not_its(self):
        """The pointer inside a focus window still reads the soil (D322)."""
        view = _view([_focus(FocusKind.WINDOW)])
        try:
            item = _drawn(view)[0]
            assert not item.shape().contains(QPointF(25, 15))
            assert item.shape().contains(QPointF(25, 12))
        finally:
            view.close()


class TestAnEditShows:

    def test_from_the_menu_and_from_an_agent(self):
        from PySide6.QtWidgets import QInputDialog
        from ogr_gui.main_window import MainWindow
        QApplication.instance() or QApplication([])
        w = MainWindow()
        raw = QInputDialog.__dict__.get("getItem")
        try:
            w.act_load_demo()
            w._read_points = lambda title, n: list(_POINTS[FocusKind.LINE])
            w._add_focus(FocusKind.LINE)
            assert [i.focus.enabled for i in _drawn(w.canvas)] == [True]

            def pick(answer):
                QInputDialog.getItem = staticmethod(
                    lambda _s, _t, _l, items, *a, **k: (items[answer.pop(0)],
                                                        True))
            pick([0, 0])                      # the first one, enable/disable
            w._manage_focus()
            assert [i.focus.enabled for i in _drawn(w.canvas)] == [False]
            # as an agent's edit reaches it: the project is told
            w.project.focus_objects.append(_focus(FocusKind.POINT))
            w.project._notify("focus_changed")
            assert len(_drawn(w.canvas)) == 2
            pick([2])                         # (delete all)
            w._manage_focus()
            assert _drawn(w.canvas) == []
        finally:
            if raw is None:
                delattr(QInputDialog, "getItem")
            else:
                QInputDialog.getItem = raw
            w.project.is_dirty = False
            w.close()

    def test_interpret_shows_them_too(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_gui.interpret_window import InterpretWindow
        QApplication.instance() or QApplication([])
        p = build_demo_project()
        p.focus_objects.append(_focus(FocusKind.TANGENT))
        win = InterpretWindow(p, {}, None)
        try:
            assert len(_drawn(win.canvas)) == 1
        finally:
            win.close()
