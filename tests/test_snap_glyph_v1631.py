# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.631 — every snap glyph is painted.

The invariant
-------------
The canvas marks where the cursor has snapped with a glyph of its own per kind
of snap. Four of the seven (the X on a line, the diamond of an extension line
and the two right angles of ortho) added a QPointF to the QPoint that
``mapFromScene`` gives. PySide6 6.12.0 raises there, and an exception inside a
paint event only reaches the console: the glyph was missing and no test saw it.

So what is looked at is the PICTURE, never the absence of an exception: the
marker's orange has to be at the pixels its shape goes through, for every kind
the enumeration has, and for one snapped with a real move of the mouse.

Cost: one CanvasView, no window and no analysis.
"""
from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

_C: list = []

#: A few pixels each glyph goes through, from the snapped point.
_THROUGH = {
    "VERTEX": ((8, 0), (-8, 0), (0, 8), (0, -8)),
    "LINE": ((-5, -5), (5, 5), (-5, 5), (5, -5)),
    "GRID": ((-4, 0), (4, 0), (0, -4), (0, 4)),
    "ENDPOINT": ((0, 0), (-4, -4), (4, 4)),
    "EXTENSION": ((-3, -2), (3, -2), (-3, 2), (3, 2)),
    "ORTHO_H": ((-5, 0), (0, -5)),
    "ORTHO_V": ((-5, 0), (0, -5)),
}


def _canvas():
    from PySide6.QtWidgets import QApplication
    from ogr_core.geometry import (Boundary, BoundaryType, Polyline, Vertex)
    from ogr_core.project import Project
    from ogr_gui.canvas.canvas_view import CanvasView
    app = QApplication.instance() or QApplication([])
    if not _C:
        _C.append(CanvasView())
    c = _C[0]
    p = Project("snap glyphs")
    p.add_boundary(Boundary(
        btype=BoundaryType.EXTERNAL, polyline=Polyline(
            vertices=[Vertex(*v) for v in
                      ((0, 0), (50, 0), (50, 20), (0, 20))], closed=True)))
    c.set_project(p)
    c.resize(900, 600)
    c.show()
    app.processEvents()
    c.zoom_all()
    return c


def _orange(canvas, at, offsets):
    """The offsets, in pixels from the model point ``at``, where the picture
    of the canvas has the marker's orange within a pixel."""
    image = canvas.viewport().grab().toImage()
    ratio = image.devicePixelRatio()
    p = canvas.mapFromScene(*at)

    def lit(dx, dy):
        for ex in (-1, 0, 1):
            for ey in (-1, 0, 1):
                q = image.pixelColor(int((p.x() + dx + ex) * ratio),
                                     int((p.y() + dy + ey) * ratio))
                if q.red() > 230 and 130 < q.green() < 200 and q.blue() < 90:
                    return True
        return False
    return [o for o in offsets if lit(*o)]


class TestEverySnapGlyphIsPainted:

    def test_each_kind_shows_its_shape(self):
        from ogr_core.geometry import Vertex
        from ogr_gui.canvas.snap_engine import SnapKind, SnapResult
        kinds = [k for k in SnapKind if k is not SnapKind.NONE]
        # a kind added later has to say here what it looks like
        assert {k.name for k in kinds} == set(_THROUGH)
        c, at, missing = _canvas(), (23.0, 11.0), {}
        try:
            for kind in kinds:
                through = _THROUGH[kind.name]
                c._last_snap = None
                assert _orange(c, at, through) == [], kind      # the premise
                c._last_snap = SnapResult(point=Vertex(*at), kind=kind)
                seen = _orange(c, at, through)
                if seen != list(through):
                    missing[kind.name] = sorted(set(through) - set(seen))
        finally:
            c._last_snap = None
            c.hide()
        assert not missing, missing

    def test_moving_over_a_line_marks_it_with_the_x(self):
        from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
        from PySide6.QtGui import QMouseEvent
        from PySide6.QtWidgets import QApplication
        from ogr_gui.canvas.snap_engine import SnapKind
        from ogr_gui.canvas.tool_mode import ToolMode
        c = _canvas()
        try:
            c.set_tool_mode(ToolMode.DRAW_MATERIAL)
            # near the ground line, away from its vertices and its middle
            pos, view = c.mapFromScene(18.3, 20.0) + QPoint(0, 3), c.viewport()
            # sent to the canvas itself: QTest.mouseMove moves the cursor of
            # the platform, and a window another test left open at the same
            # place takes the event (seen in the whole suite, never alone)
            QApplication.sendEvent(view, QMouseEvent(
                QEvent.MouseMove, QPointF(pos), QPointF(view.mapToGlobal(pos)),
                Qt.NoButton, Qt.NoButton, Qt.NoModifier))
            snap = c._last_snap
            assert snap is not None and snap.kind == SnapKind.LINE, snap
            at = (snap.point.x, snap.point.y)
            assert _orange(c, at, _THROUGH["LINE"]) == list(_THROUGH["LINE"])
        finally:
            c.set_tool_mode(ToolMode.SELECT)
            c.hide()
