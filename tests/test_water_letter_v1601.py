# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""The W, P or D of a water surface sits in its disc (v0.1.601, D521).

Invariant: the letter, which keeps its size on the screen, is centred on the
disc at the midpoint of its line, at any zoom. Its centring offset was in
pixels and was added to a position in metres, so the letter of the demo slope
fell fifteen metres below its line, under the model.

Measured where the user sees it: the letter's rectangle through its device
transformation, in pixels of the view.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QGraphicsEllipseItem, QGraphicsTextItem)


def _canvas(kinds):
    """The demo slope with one line of each of ``kinds``, on a shown view."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.project.demo import build_demo_project
    from ogr_gui.canvas.canvas_view import CanvasView
    QApplication.instance() or QApplication([])
    p = build_demo_project()
    p.boundaries[:] = [b for b in p.boundaries
                       if b.btype is BoundaryType.EXTERNAL]
    for i, kind in enumerate(kinds):
        y = 4.0 + 4.0 * i
        p.boundaries.append(Boundary(
            btype=BoundaryType[kind],
            polyline=Polyline([Vertex(0, y), Vertex(50, y)], closed=False)))
    view = CanvasView()
    view.resize(900, 600)
    view.show()
    view.set_project(p)
    QApplication.processEvents()
    return view


def _letters(view):
    """``{letter: (its centre, the centre of its disc, the disc's radius)}``
    in pixels of the view."""
    to_view = view.viewportTransform()
    discs = [i for i in view.scene().items()
             if isinstance(i, QGraphicsEllipseItem) and i.zValue() == 20.0]
    out = {}
    for item in view.scene().items():
        if not isinstance(item, QGraphicsTextItem):
            continue
        at = item.deviceTransform(to_view).mapRect(
            item.boundingRect()).center()
        disc = min((to_view.mapRect(d.sceneBoundingRect()) for d in discs),
                   key=lambda r: abs(r.center().y() - at.y())
                   + abs(r.center().x() - at.x()))
        out[item.toPlainText()] = (at, disc.center(), disc.width() / 2.0)
    return out


class TestTheLetterIsInItsDisc:

    def test_each_letter_is_in_its_disc_at_two_zooms(self):
        view = _canvas(("WATER_TABLE", "PIEZOMETRIC", "DRAWDOWN"))
        try:
            for factor in (1.0, 4.0, 0.1):
                view.scale(factor, factor)
                seen = _letters(view)
                assert set(seen) == {"W", "P", "D"}, seen
                for letter, (at, disc, _radius) in seen.items():
                    off = max(abs(at.x() - disc.x()), abs(at.y() - disc.y()))
                    assert off < 1.0, (letter, factor, off)
        finally:
            view.close()

    def test_the_letter_stays_on_its_line_when_the_view_is_not_redrawn(self):
        """The offset is not worked out from the zoom of the moment the scene
        was drawn: the wheel changes the zoom without redrawing it."""
        view = _canvas(("WATER_TABLE",))
        try:
            view.scale(7.0, 7.0)
            at, disc, radius = _letters(view)["W"]
            assert abs(at.y() - disc.y()) < min(1.0, radius)
        finally:
            view.close()
