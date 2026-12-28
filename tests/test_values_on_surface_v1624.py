# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
A quantity drawn on the slip surface itself (spec 012, RF-4).

INVARIANT.

* Each value stands off its base along the normal that leaves the mass, in
  proportion to the largest, which takes the size asked: in pixels at every
  zoom, or in metres.
* Every option moves the drawing (rule 7): the datum, bars or line, the
  labels, the side of the negatives, the fill, the size and its unit.
* A slice without a value leaves a gap, not a zero.
* Remove takes it away; a rebuilt scene or another surface brings it again.
"""
from __future__ import annotations

import math
import sys

from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import (QApplication, QGraphicsPathItem,  # noqa: E402
                               QGraphicsPolygonItem,
                               QGraphicsSimpleTextItem)


def _window(mid="spencer", lang="en"):
    from test_slice_panel_v1624 import _Window
    return _Window(mid, lang)


def _solved():
    from test_moment_summary_v1624 import _circle, _project, _solve
    return _solve("bishop_simplified", _project(water=True), _circle(), 12)


def _drawn(w, kind=None) -> list:
    return [i for i in w.canvas.scene().items()
            if getattr(i, "_is_surface_value", False)
            and (kind is None or isinstance(i, kind))]


class TestTheGeometry:
    def _tips(self, spec, vals, size=2.0):
        """``{slice: signed offset along the outward normal}`` of the bars."""
        from ogr_gui import surface_values as V
        res = _solved()
        d = V.diagram(res, spec, vals, V.largest([vals]), size)
        out = {}
        live = [i for i, v in enumerate(vals) if v is not None]
        assert len(d.areas) == len(live)
        for i, (a, b, b2, a2) in zip(live, d.areas):
            s = res.slices[i]
            assert a == (s.base_x_left, s.base_y_left)
            assert b == (s.base_x_right, s.base_y_right)
            nx, ny = math.sin(s.base_angle), -math.cos(s.base_angle)
            off = (a2[0] - a[0], a2[1] - a[1])
            assert abs(off[0] * -ny + off[1] * nx) < 1e-12    # on the normal
            assert abs((b2[0] - b[0]) - off[0]) < 1e-12
            out[i] = off[0] * nx + off[1] * ny
        return out

    def test_in_proportion_and_out_of_the_mass(self):
        from ogr_gui.surface_values import SurfaceValues
        vals = [float(i) for i in range(1, 13)]
        tips = self._tips(SurfaceValues(), vals)
        for i, v in enumerate(vals):
            assert abs(tips[i] - 2.0 * v / 12.0) < 1e-12
        res = _solved()
        s = res.slices[6]                 # below the base: the stable side
        assert -math.cos(s.base_angle) < 0.0

    def test_the_side_of_the_negatives(self):
        from ogr_gui.surface_values import SurfaceValues
        vals = [-3.0, 6.0] + [1.0] * 10
        same = self._tips(SurfaceValues(), vals)
        other = self._tips(SurfaceValues(opposite=True), vals)
        assert abs(same[0] - 1.0) < 1e-12 and abs(other[0] + 1.0) < 1e-12
        assert same[1] == other[1] > 0.0

    def test_a_slice_without_a_value_is_a_gap(self):
        from ogr_gui import surface_values as V
        vals = [1.0] * 5 + [None] + [2.0] * 6
        self._tips(V.SurfaceValues(), vals)
        d = V.diagram(_solved(), V.SurfaceValues(style=V.LINE), vals, 2.0,
                      1.0)
        assert [len(s) for s in d.strokes] == [5 + 2, 6 + 2]

    def test_the_labels(self):
        from ogr_gui import surface_values as V
        from ogr_gui.i18n import current_language, set_language
        before = current_language()
        set_language("en")
        try:
            vals = [float(i) for i in range(12)]
            few = V.diagram(_solved(), V.SurfaceValues(), vals, 11.0, 1.0)
            assert [t for _x, _y, t in few.labels] == ["max 11.00 kPa",
                                                       "min 0.00 kPa"]
            every = V.diagram(_solved(), V.SurfaceValues(labels=V.ALL), vals,
                              11.0, 1.0)
            assert [t for _x, _y, t in every.labels] == [
                "%.2f" % v for v in vals]
        finally:
            set_language(before)

    def test_every_quantity_is_the_methods(self):
        from ogr_gui import surface_values as V
        res = _solved()
        for key in V.QUANTITIES:
            vals = V.values(res, key)
            assert len(vals) == len(res.slices)
            assert all(v is not None for v in vals), key
        i, s = 5, res.slices[5]
        assert abs(V.values(res, "sigma_n")[i]
                   - res.base_normal_force[i] / s.base_length) < 1e-9
        assert abs(V.values(res, "tau_f")[i]
                   - res.base_shear_strength[i] / s.base_length) < 1e-9


class TestTheWindow:
    def _open(self, w):
        w._values_on_surface()
        dlg = w._surface_values_dialog
        assert not dlg.isModal()
        assert _drawn(w) == []           # nothing before it is asked
        dlg.btn_draw.click()
        return dlg

    def test_each_choice_moves_the_drawing_and_remove_takes_it(self):
        with _window() as w:
            dlg = self._open(w)
            n = len(w._slice_surfaces()[0].slices)
            assert len(_drawn(w, QGraphicsPathItem)) == n
            assert len(_drawn(w, QGraphicsPolygonItem)) == n
            assert len(_drawn(w, QGraphicsSimpleTextItem)) == 3
            dlg.chk_fill.setChecked(False)
            assert _drawn(w, QGraphicsPolygonItem) == []
            dlg.cbo_style.setCurrentIndex(1)
            assert len(_drawn(w, QGraphicsPathItem)) == 1
            dlg.cbo_labels.setCurrentIndex(1)
            assert len(_drawn(w, QGraphicsSimpleTextItem)) == n + 1

            def height():
                (item,) = _drawn(w, QGraphicsPathItem)
                return item.path().boundingRect().height()
            before = height()
            dlg.spn_size.setValue(2.0 * dlg.spn_size.value())
            assert height() > 1.2 * before
            words = {i.text() for i in _drawn(w, QGraphicsSimpleTextItem)}
            dlg.cbo_quantity.setCurrentIndex(
                dlg.cbo_quantity.findData("weight"))
            assert words != {i.text()
                             for i in _drawn(w, QGraphicsSimpleTextItem)}
            dlg.btn_remove.click()
            assert _drawn(w) == [] and not dlg.btn_remove.isEnabled()
            dlg.chk_fill.setChecked(True)     # and it stays away
            assert _drawn(w) == []

    def test_pixels_keep_their_size_and_metres_theirs(self):
        with _window() as w:
            dlg = self._open(w)
            w.canvas.zoom_all()

            def longest():
                """The largest bar, in model units."""
                return max(math.dist(
                    (i.polygon()[1].x(), i.polygon()[1].y()),
                    (i.polygon()[2].x(), i.polygon()[2].y()))
                    for i in _drawn(w, QGraphicsPolygonItem))

            def px():
                return longest() * abs(w.canvas.transform().m11())
            assert abs(px() - 80.0) < 1e-6
            w.canvas.zoom_by(2.0)
            assert abs(px() - 80.0) < 1e-6
            dlg.cbo_unit.setCurrentIndex(1)
            assert abs(px() - 80.0) < 1.0     # as it was, to its decimals
            size = dlg.spn_size.value()
            assert abs(longest() - size) < 1e-9
            w.canvas.zoom_by(2.0)
            assert abs(longest() - size) < 1e-9

    def test_it_comes_back_with_the_scene_and_goes_with_the_slice_alone(self):
        with _window() as w:
            self._open(w)
            n = len(_drawn(w))
            w.canvas.refresh_scene()
            w._refresh_canvas_with_highlights()
            assert len(_drawn(w)) == n
            w._set_geometry_hidden(True)
            assert _drawn(w) == []
            w._set_geometry_hidden(False)
            assert len(_drawn(w)) == n
            w._on_surface_picked(3)
            res = w._selected_result
            (caption,) = [i for i in _drawn(w, QGraphicsSimpleTextItem)
                          if "stress" in i.text()]
            assert abs(caption.pos().x()
                       - res.slices[0].base_x_left) < 1e-9

    def test_the_menu_opens_it(self):
        with _window() as w:
            (act,) = [a for m in w.menuBar().actions() if m.menu()
                      for a in m.menu().actions()
                      if a.text() == "Draw Values on Surface..."]
            act.trigger()
            assert w._surface_values_dialog.isVisible()

