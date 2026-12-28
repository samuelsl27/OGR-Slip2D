# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The contours of the groundwater in Interpret (v0.1.626, D570).

The defect: with a groundwater field chosen in View > Contour Options the
legend changed to that field and the canvas went on painting the slip
centres, FACTORS OF SAFETY, in its scale (measured on the demo: twenty
factors, 1.139 to 8.960, on a scale of -81.3 to 183.2 kPa). And Groundwater >
Contour Options stored what it was told and drew nothing.

INVARIANT.

* No value is painted in the scale of another quantity: with a field of the
  water the map of centres and the surfaces' colours are off, and the field
  itself is drawn: at every node inside the mesh the colour is that of the
  node's own value in ``seepage_result``.
* Every option moves the drawing, from both menu entries (rule 7).
* Back at the factor of safety the canvas is what it was, pixel by pixel.
* The legend says the field and its unit, the project's.
* A field that is no longer there leaves the scale of the results; one
  computed again is drawn on a scale of its own.
"""
from __future__ import annotations

import contextlib
import copy
import dataclasses
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QPointF  # noqa: E402
from PySide6.QtWidgets import (QApplication, QDialog,  # noqa: E402
                               QGraphicsRectItem)

FIELDS = ("pore_pressure", "total_head", "pressure_head")
_CACHE: dict = {}


def _seepage(p, left):
    from ogr_core.fem.seepage import (BCType, UnsaturatedSeepageSolver,
                                      default_boundary_conditions)
    mesh = p.fem_mesh
    bcs = default_boundary_conditions(mesh)
    xs = [n.x for n in mesh.nodes]
    for i, n in enumerate(mesh.nodes):
        if abs(n.x - min(xs)) < 1e-6:
            bcs.add_node(i, BCType.TOTAL_HEAD, left)
        elif abs(n.x - max(xs)) < 1e-6:
            bcs.add_node(i, BCType.TOTAL_HEAD, 10.0)
    return UnsaturatedSeepageSolver(
        mesh, {m.id: m.hydraulic for m in p.materials}, relaxation=0.4,
        max_iterations=60, tolerance=1e-4).solve_unsaturated(bcs)


def _case():
    """The demo with a small search and a steady field, computed once; the
    fields are put back before each window."""
    if not _CACHE:
        from ogr_core.fem.generator import generate_mesh_for_project
        from ogr_core.hydraulic import HydraulicProperties
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_project()
        s = p.settings.search
        s.grid_nx = s.grid_ny = s.radius_increment = 4
        for m in p.materials:
            m.hydraulic = HydraulicProperties(ks=1e-5)
        p.fem_mesh = generate_mesh_for_project(p, target_elements=150)
        p.seepage_result = _seepage(p, 20.0)
        _CACHE.update(p=p, field=p.seepage_result, res=run_analysis(
            p, ["bishop_simplified"], allow_unconfigured=True).results)
    _CACHE["p"].seepage_result = _CACHE["field"]
    return _CACHE["p"], _CACHE["res"]


@contextlib.contextmanager
def _window():
    from ogr_gui.i18n import current_language, set_language
    from ogr_gui.interpret_window import InterpretWindow
    QApplication.instance() or QApplication([])
    was = current_language()
    set_language("en")
    p, res = _case()
    w = InterpretWindow(p, res, None)
    w.resize(1200, 760)
    w.show()
    QApplication.processEvents()
    w.canvas.zoom_all()
    w._draw_contours()          # settles the legend's dock
    QApplication.processEvents()
    try:
        yield w
    finally:
        w.close()
        w.deleteLater()
        QApplication.processEvents()
        p.seepage_result = _CACHE["field"]
        set_language(was)


def _accept(open_dialog, field=None, **changes):
    """The real dialog, a field chosen in its list, and accepted."""
    from ogr_gui.dialogs import contour_options_dialog as COD
    seen = {}

    def run(self):
        seen["fields"] = [self.cbo_field.itemData(i)
                          for i in range(self.cbo_field.count())]
        seen["start"] = self.cbo_field.currentData()
        if field is not None:
            self.cbo_field.setCurrentIndex(self.cbo_field.findData(field))
        self.settings = dataclasses.replace(self._collect(), **changes)
        return int(QDialog.DialogCode.Accepted)
    cls = COD.ContourOptionsDialog
    old = cls.__dict__.get("exec")
    cls.exec = run
    try:
        open_dialog()
    finally:
        if old is None:
            del cls.exec
        else:
            cls.exec = old
    QApplication.processEvents()
    return seen


def _image(w):
    QApplication.processEvents()
    return w.canvas.viewport().grab().toImage()


def _cells(w) -> list:
    return [i for i in w.canvas._result_items
            if isinstance(i, QGraphicsRectItem)]


def _bands(w) -> list:
    from ogr_gui.canvas.canvas_view import FIELD_Z
    return [i for i in w.canvas.scene().items() if i.zValue() == FIELD_Z]


def _inside(mesh) -> list:
    """The nodes that are on no edge of the mesh."""
    from collections import Counter
    edges = Counter()
    for e in mesh.elements:
        a, b, c = e.nodes
        edges.update(tuple(sorted(s)) for s in ((a, b), (b, c), (c, a)))
    outer = {n for edge, k in edges.items() if k == 1 for n in edge}
    return [i for i in range(len(mesh.nodes)) if i not in outer]


class TestEachFieldIsDrawnInItsOwnScale:
    def test_the_colour_at_a_node_is_that_of_its_value(self):
        with _window() as w:
            p = w.project
            assert _cells(w) and not _bands(w)
            for field in FIELDS:
                seen = _accept(w._contour_options, field)
                assert set(seen["fields"]) == {"fos", *FIELDS}
                assert w.contours.field == field
                # nothing of the factors is painted in this scale
                assert not _cells(w)
                assert w.canvas._contour_colour_fn is None
                bands = _bands(w)
                values = getattr(p.seepage_result, field)
                s = w.contours
                levels = s.levels()
                checked = 0
                for i in _inside(p.fem_mesh):
                    v = values[i]
                    if min(abs(v - lv) for lv in levels) < 1e-6 * s.span:
                        continue        # on the line between two colours
                    node = p.fem_mesh.nodes[i]
                    here = {b.brush().color().name() for b in bands
                            if b.path().contains(QPointF(node.x, node.y))}
                    assert here == {s.colour_for(v)}, (field, i, v, here)
                    checked += 1
                assert checked > 20, checked
                # and they are not all of one colour
                assert len({b.brush().color().name() for b in bands}) >= 6

    def test_the_legend_says_the_field_and_the_projects_unit(self):
        with _window() as w:
            p = w.project
            _accept(w._contour_options, "pore_pressure")
            assert w.legend._title == "Pore pressure [kPa]"
            low = w.contours.vmin
            assert abs(low - min(p.seepage_result.pore_pressure)) < 1e-9
            _accept(w._contour_options, "total_head")
            assert w.legend._title == "Total head [m]"
            units = p.settings.units
            was = units.system_id
            units.system_id = "imperial_psf"
            try:
                from ogr_core.units.quantities import Quantity
                _accept(w._contour_options, "pore_pressure")
                assert w.legend._title == "Pore pressure [psf]"
                want = units.get_system().to_user(low, Quantity.PRESSURE)
                assert abs(want / low) > 20.0      # control: it converts
                assert abs(w.contours.vmin - want) < 1e-9
            finally:
                units.system_id = was


class TestEveryOptionMovesTheDrawing:
    def test_from_both_entries(self):
        from ogr_gui.contours import ContourMode
        with _window() as w:
            _accept(w._contour_options, "pore_pressure")
            for entry in (w._act_gw_contours.trigger, w._contour_options):
                for change in (dict(palette="Hot to cold"),
                               dict(intervals=4),
                               dict(reverse=True),
                               dict(auto_range=False, vmin=0.0, vmax=50.0),
                               dict(mode=ContourMode.LINES),
                               dict(mode=ContourMode.FILLED_LINES),
                               dict(mode=ContourMode.SMOOTH),
                               dict(mode=ContourMode.OFF)):
                    _accept(entry, "total_head")
                    _accept(entry, "pore_pressure")
                    before = _image(w)
                    _accept(entry, **change)
                    assert _image(w) != before, change
                    if change.get("mode") == ContourMode.OFF:
                        assert not _bands(w) and not _cells(w)

    def test_the_opacity_too(self):
        """The settings carry one; the dialog has no box for it."""
        with _window() as w:
            _accept(w._contour_options, "pore_pressure")
            before = _image(w)
            w.contours.opacity = 0.4
            w._draw_contours()
            assert _image(w) != before

    def test_the_groundwater_entry_starts_at_a_field_of_the_water(self):
        with _window() as w:
            before = _image(w)
            seen = _accept(w._act_gw_contours.trigger)
            assert seen["start"] == "pore_pressure"
            assert w.contours.field == "pore_pressure"
            assert _bands(w) and _image(w) != before
            _accept(w._contour_options, "total_head")
            assert _accept(w._act_gw_contours.trigger)["start"] == \
                "total_head"

    def test_supplemental_contours_add_their_lines(self):
        with _window() as w:
            _accept(w._contour_options, "pore_pressure")
            n = len(_bands(w))
            w._act_supp_contours.setChecked(True)
            assert len(_bands(w)) > n
            w._act_supp_contours.setChecked(False)
            assert len(_bands(w)) == n


class TestTheResultsAreBack:
    def test_the_factor_again_pixel_by_pixel(self):
        with _window() as w:
            before = _image(w)
            _accept(w._act_gw_contours.trigger)
            assert _image(w) != before
            _accept(w._contour_options, "fos")
            assert _image(w) == before
            _accept(w._act_gw_contours.trigger)
            w._reset_view()
            assert w.contours.field == "fos" and _cells(w) and not _bands(w)

    def test_a_field_that_is_gone_and_one_computed_again(self):
        with _window() as w:
            p = w.project
            _accept(w._contour_options, "total_head")
            top = w.contours.vmax
            p.seepage_result = _seepage(p, 15.0)
            w.canvas.refresh_scene()
            assert w.contours.vmax < top - 1.0 and _bands(w)
            p.seepage_result = None
            w.canvas.refresh_scene()
            w._refresh_canvas_with_highlights()
            assert w.contours.field == "fos"
            assert w.legend._title == "Factor of safety"
            assert _cells(w) and not _bands(w)
            w._gate_groundwater()
            act = w._act_gw_contours
            assert not act.isEnabled() and act.statusTip() == \
                "Requires a computed groundwater analysis."

    def test_water_at_rest_is_one_colour(self):
        """The total head of water at rest is one number, with the round-off
        of a solver on it: at a level of 1000 m that is 1e-13 of it, and
        eight levels in so little are one number too."""
        from ogr_gui.contours import ContourMode
        with _window() as w:
            p = w.project
            n = len(p.fem_mesh.nodes)
            still = copy.copy(p.seepage_result)
            still.total_head = [1000.0 + 1.2e-13 * (i % 3) * 1000
                                for i in range(n)]
            p.seepage_result = still
            _accept(w._contour_options, "total_head")
            assert len({b.brush().color().name() for b in _bands(w)}) == 1
            assert w.contours.span > 1.0
            for mode in ContourMode:            # and a range of one number
                _accept(w._contour_options, mode=mode, auto_range=False,
                        vmin=1000.0, vmax=1000.0)
                if mode not in (ContourMode.OFF, ContourMode.LINES):
                    assert _bands(w), mode

    def test_the_slice_alone_has_no_field_under_it(self):
        with _window() as w:
            _accept(w._contour_options, "pore_pressure")
            w._set_geometry_hidden(True)
            assert not _bands(w) and not _cells(w)
            w._set_geometry_hidden(False)
            assert _bands(w)
