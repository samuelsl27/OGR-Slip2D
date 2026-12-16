# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.571 (D481) — GLE takes an interslice function defined by points, and an
interslice function it does not know is never replaced in silence.

Up to 0.1.570 ``ogr_slip2d.methods.gle.interslice_function`` looked the
stored id up and fell back to the half sine when it was not there. Problem
25 of the verification bank uses a function given by points, and its GLE
came out +7.2 % from the reference (+5.85 % with 0.1.570) with nothing in
the project or the result saying so.

The invariants:

* **against a published case (rule 1).** Problem 25 of the reference's
  slope stability verification manual (pp. 100-102): the bearing capacity
  of a weightless, frictionless slope loaded at its crest with Prandtl's
  critical pressure (Chen, Z.Y. & Shao, C.M. (1988), "Evaluation of minimum
  factor of safety in slope stability analysis", *Can. Geotech. J.* 25(4),
  735-748), evaluated on the reference's own slip surface with the
  interslice function the manual tabulates, f = 1, 1, 0, 0 at x = 0, 0.3,
  0.6, 1. The manual publishes GLE 1.009; OGR must be within 1 %. With the
  half sine it is not (rule 7: the points move the number);
* the function interpolates linearly between its points, holds them at
  the nodes, and two points at one height make GLE the constant-function
  GLE exactly (an identity, not a captured value);
* points that cannot define a function raise, each with its reason;
* **an unknown id is an error** (``UnknownInterslice``), and a run leaves
  GLE out with a note naming it while the other methods still run, through
  both doors (``evaluate_surfaces`` and ``run_analysis``); bad points the
  same, with the reason as a nested code.

* **the project keeps them** (OGR-Core 0.2.29,
  ``MethodsSettings.interslice_points``): saved and opened, the same GLE;
* **the API** offers ``points`` and refuses, in the whole batch, points
  that cannot define a function (the same rule the run asks);
* **the window** (Project Settings, Methods): the stored points are shown
  and written back, a comma is a decimal point, a cell that is not a number
  is said under the table and kept for the run to name, another shape keeps
  the points, and what the table writes moves the number (rule 7).

Cost: one surface evaluated some fifteen times on a 40-slice model, one
small path search on the demo project and a few settings pages never
shown. About 4 s.
"""
from __future__ import annotations

import math

#: The function the manual tabulates for problem 25.
_F25 = [(0.0, 1.0), (0.3, 1.0), (0.6, 0.0), (1.0, 0.0)]

#: GLE published for problem 25 with that function.
_GLE25 = 1.009

#: The reference's critical surface of problem 25: the bases of its slices,
#: read from the original file (Prandtl's passive wedge, the 30-degree fan
#: and the active wedge, ``02_Slide2_Problema025`` of the bank).
_SURFACE25 = [
    (0.7735, 1.3397), (1.29889230769231, 1.48047692307692),
    (1.82428461538462, 1.62125384615385), (2.34967692307692, 1.76203076923077),
    (2.87506923076923, 1.90280769230769), (3.40046153846154, 2.04358461538462),
    (3.92585384615385, 2.18436153846154), (4.45124615384615, 2.32513846153846),
    (4.97663846153846, 2.46591538461538), (5.50203076923077, 2.60669230769231),
    (6.02742307692308, 2.74746923076923), (6.55281538461539, 2.88824615384615),
    (7.07820769230769, 3.02902307692308), (7.6036, 3.1698),
    (8.0415277737189, 3.31847329578726), (8.47945554743779, 3.46714659157453),
    (8.89423388208927, 3.67170322671106), (9.30901221674076, 3.87625986184759),
    (9.69354565007288, 4.13320056030631), (10.078079083405, 4.39014125876503),
    (10.7735, 5.0), (11.2735, 5.5), (11.7735, 6.0), (12.2735, 6.5),
    (12.7735, 7.0), (13.2735, 7.5), (13.7735, 8.0), (14.2735, 8.5),
    (14.7735, 9.0), (15.2735, 9.5), (15.7735, 10.0),
]


def _prandtl_slope():
    """Problem 25: a 10 m slope at 60 degrees, c = 49 kPa, phi = 0, no
    weight, q = 2c(1 + pi/2 - psi) = 149.31 kPa over the 10 m next to the
    crest."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.loads import DistributedLoad, LoadDistribution
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection

    h = 10.0
    crest = h / math.tan(math.radians(60.0))
    p = Project("Prandtl slope")
    ext = Polyline(vertices=[Vertex(0, 0), Vertex(20, 0), Vertex(20, h),
                             Vertex(crest + 10.0, h), Vertex(crest, h)],
                   closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    soil = Material(name="Soil", unit_weight=1e-6, sat_unit_weight=1e-6,
                    strength=MohrCoulomb(cohesion=49.0, friction_angle=0.0))
    p.materials = [soil]
    p.assign_material_at(*p.resolve_regions()[0].centroid(), soil.id)
    p.add_distributed_load(DistributedLoad(
        start=Vertex(crest, h), end=Vertex(crest + 10.0, h),
        magnitude_1=149.31, distribution=LoadDistribution.CONSTANT))
    p.settings.units.failure_direction = FailureDirection.RIGHT_TO_LEFT
    m = p.settings.methods
    m.enabled_methods = ["spencer", "gle_morgenstern_price"]
    m.num_slices = 40
    m.tolerance = 1e-4
    return p


def _surface25():
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=Polyline(
        [Vertex(x, y) for x, y in _SURFACE25]))


def _gle25(function, points=None):
    from ogr_slip2d.analysis_runner import evaluate_surfaces
    p = _prandtl_slope()
    p.settings.methods.interslice_function = function
    p.settings.methods.interslice_points = points
    out = evaluate_surfaces(p, _surface25(), ["gle_morgenstern_price"],
                            allow_unconfigured=True)
    r = out.results["gle_morgenstern_price"]
    assert r is not None and r.is_valid, out.warnings
    return r.fos


def _codes(warnings):
    """Every code a run's warnings carry, nested ones included."""
    out = []

    def walk(v):
        code = getattr(v, "code", None)
        if code:
            out.append(code)
        for a in (getattr(v, "args", None) or {}).values():
            if isinstance(a, dict) and "code" in a:
                out.append(a["code"])
                walk_dict(a)
            else:
                walk(a)

    def walk_dict(d):
        for a in (d.get("args") or {}).values():
            if isinstance(a, dict) and "code" in a:
                out.append(a["code"])
                walk_dict(a)

    for w in warnings:
        walk(w)
    return out


# ======================================================================
class TestAgainstThePublishedCase:

    def test_problem_25_gle_with_its_points(self):
        fos = _gle25("points", _F25)
        assert abs(fos - _GLE25) / _GLE25 < 0.01, fos

    def test_the_half_sine_is_not_it(self):
        """Rule 7: what 0.1.570 computed in silence is another number."""
        points = _gle25("points", _F25)
        sine = _gle25("half_sine")
        assert abs(sine - _GLE25) / _GLE25 > 0.03, sine
        assert abs(sine - points) > 0.03, (sine, points)


# ======================================================================
class TestTheFunction:

    def test_it_holds_its_points_and_interpolates_between_them(self):
        from ogr_slip2d.methods.gle import points_function
        f = points_function(_F25)
        for x, y in _F25:
            assert f(2.0 + 10.0 * x, 2.0, 12.0) == y
        assert math.isclose(f(2.0 + 4.5, 2.0, 12.0), 0.5)
        assert math.isclose(f(2.0 + 1.5, 2.0, 12.0), 1.0)

    def test_two_points_at_one_height_are_the_constant_function(self):
        from ogr_slip2d.methods.gle import (GLEMorgensternPrice,
                                            interslice_function)
        from ogr_slip2d.search import GridSearch
        p = _prandtl_slope()
        s = _surface25()
        out = []
        for f in (interslice_function("constant"),
                  interslice_function("points", [(0, 0.4), (1, 0.4)])):
            r = GridSearch(method=GLEMorgensternPrice(tolerance=1e-10,
                                                      interslice_func=f),
                           num_slices=40, min_area=0.0).evaluate_surface(p, s)
            out.append(r.fos)
        assert math.isclose(out[0], out[1], rel_tol=1e-6), out

    def test_points_that_cannot_define_one(self):
        from ogr_slip2d.methods.gle import (POINTS_PROBLEMS,
                                            InterslicePointsError,
                                            interslice_points_problem,
                                            points_function)
        cases = {
            "none": None,
            "not_pairs": [(0, 1), "x"],
            "few": [(0, 1)],
            "not_finite": [(0, 1), (1, math.nan)],
            "not_increasing": [(0, 1), (0.5, 1), (0.5, 0), (1, 0)],
            "not_0_1": [(0.1, 1), (1, 0)],
        }
        assert set(cases) == set(POINTS_PROBLEMS)
        for why, points in cases.items():
            assert interslice_points_problem(points) == why, why
            try:
                points_function(points)
            except InterslicePointsError as e:
                assert str(e) == POINTS_PROBLEMS[why]
            else:
                raise AssertionError(why)
        assert interslice_points_problem(_F25) is None


# ======================================================================
class TestNothingIsReplacedInSilence:

    def test_an_unknown_id_raises(self):
        from ogr_slip2d.methods.gle import UnknownInterslice, interslice_function
        try:
            interslice_function("user_defined")
        except UnknownInterslice:
            return
        raise AssertionError("accepted")

    def test_a_surface_leaves_gle_out_with_its_note(self):
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        p = _prandtl_slope()
        p.settings.methods.interslice_function = "user_defined"
        out = evaluate_surfaces(p, _surface25(),
                                ["spencer", "gle_morgenstern_price"],
                                allow_unconfigured=True)
        assert "gle_morgenstern_price" not in out.results
        assert out.results["spencer"] is not None
        assert "method.gle_unknown_function" in _codes(out.warnings)

    def test_bad_points_leave_gle_out_with_the_reason(self):
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        p = _prandtl_slope()
        p.settings.methods.interslice_function = "points"
        p.settings.methods.interslice_points = [(0, 1), (0.5, 1)]
        out = evaluate_surfaces(p, _surface25(), ["gle_morgenstern_price"],
                                allow_unconfigured=True)
        assert "gle_morgenstern_price" not in out.results
        codes = _codes(out.warnings)
        assert "method.gle_bad_points" in codes, codes
        assert "method.gle_points_not_0_1" in codes, codes

    def test_a_run_leaves_gle_out_and_runs_the_rest(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_project()
        s = p.settings.search
        s.surface_type, s.search_method, s.path_num_surfaces = (
            "non_circular", "path", 10)
        s.optimize_enabled = False
        p.settings.methods.enabled_methods = ["bishop_simplified",
                                              "gle_morgenstern_price"]
        p.settings.methods.interslice_function = "user_defined"
        out = run_analysis(p)
        assert "gle_morgenstern_price" not in out.results
        assert out.results["bishop_simplified"].critical is not None
        assert "method.gle_unknown_function" in _codes(out.warnings)


# ======================================================================
# v0.1.571 with OGR-Core 0.2.29: the points live in the project
# (``MethodsSettings.interslice_points``), the API and the window.
# ======================================================================
class TestTheProjectKeepsThem:

    def test_saved_and_opened_the_factor_is_the_same(self):
        """A file round trip: the points are stored, come back as floats,
        and the opened project gives the same GLE on the same surface."""
        import os
        import tempfile
        from ogr_core.project import Project
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        p = _prandtl_slope()
        p.settings.methods.interslice_function = "points"
        p.settings.methods.interslice_points = [list(q) for q in _F25]
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "p25.ogr")
            p.save(path)
            q = Project.load(path)
        assert q.settings.methods.interslice_function == "points"
        assert q.settings.methods.interslice_points == [
            [float(x), float(f)] for x, f in _F25]
        fos = []
        for proj in (p, q):
            r = evaluate_surfaces(proj, _surface25(),
                                  ["gle_morgenstern_price"],
                                  allow_unconfigured=True)
            fos.append(r.results["gle_morgenstern_price"].fos)
        assert fos[0] == fos[1], fos


class TestTheApi:

    def _project(self):
        from ogr_core.project.demo import build_demo_project
        return build_demo_project()

    def test_the_catalogue_and_the_choices_offer_points(self):
        from ogr_api.catalog import catalog
        from ogr_api.settings_schema import choices_for
        assert "points" in choices_for("methods.interslice_function")
        assert "points" in catalog("interslice_functions")

    def test_points_are_set_in_one_batch(self):
        from ogr_api.settings_schema import apply_changes
        p = self._project()
        apply_changes(p, {"methods.interslice_function": "points",
                          "methods.interslice_points": [[0, 1], [0.3, 1],
                                                        [0.6, 0], [1, 0]]})
        assert p.settings.methods.interslice_function == "points"
        assert p.settings.methods.interslice_points == [
            [0.0, 1.0], [0.3, 1.0], [0.6, 0.0], [1.0, 0.0]]

    def test_points_that_cannot_define_one_are_refused(self):
        from ogr_api import Conflict
        from ogr_api.settings_schema import apply_changes
        p = self._project()
        before = p.settings.methods.interslice_function
        try:
            apply_changes(p, {"methods.interslice_function": "points",
                              "methods.interslice_points": [[0, 1], [0.5, 0]]})
        except Conflict as e:
            assert "x must run from 0 to 1" in e.message
        else:
            raise AssertionError("accepted")
        assert p.settings.methods.interslice_function == before
        assert p.settings.methods.interslice_points is None

    def test_an_unknown_id_is_refused(self):
        from ogr_api import InvalidArgument
        from ogr_api.settings_schema import apply_changes
        try:
            apply_changes(self._project(),
                          {"methods.interslice_function": "user_defined"})
        except InvalidArgument:
            return
        raise AssertionError("accepted")


class TestTheWindow:

    def _page(self, settings):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_gui.dialogs.project_settings_dialog import _MethodsPage
        return _MethodsPage(settings)

    def _settings(self, function="half_sine", points=None):
        from ogr_core.project.settings import ProjectSettings
        s = ProjectSettings()
        s.methods.enabled_methods = ["gle_morgenstern_price"]
        s.methods.interslice_function = function
        s.methods.interslice_points = points
        return s

    def test_the_stored_points_are_shown_and_written_back(self):
        s = self._settings("points", [[0.0, 1.0], [0.3, 1.0], [0.6, 0.0],
                                      [1.0, 0.0]])
        page = self._page(s)
        assert page.cbo_f.currentData() == "points"
        assert page.tbl_f.rowCount() == 4 and page.tbl_f.isEnabled()
        page.apply()
        assert s.methods.interslice_points == [
            [0.0, 1.0], [0.3, 1.0], [0.6, 0.0], [1.0, 0.0]]

    def test_the_table_writes_what_was_typed_comma_or_point(self):
        from PySide6.QtWidgets import QTableWidgetItem
        s = self._settings()
        page = self._page(s)
        assert not page.tbl_f.isEnabled()
        page.cbo_f.setCurrentIndex(page.cbo_f.findData("points"))
        assert page.tbl_f.isEnabled()
        for x, f in (("0", "1"), ("0,3", "1"), ("0.6", "0"), ("1", "0")):
            page.btn_f_add.click()
            r = page.tbl_f.rowCount() - 1
            page.tbl_f.setItem(r, 0, QTableWidgetItem(x))
            page.tbl_f.setItem(r, 1, QTableWidgetItem(f))
        from ogr_gui.i18n import tr
        assert page.lbl_f.text() == tr("The points define the function.")
        page.apply()
        assert s.methods.interslice_function == "points"
        assert s.methods.interslice_points == [
            [0.0, 1.0], [0.3, 1.0], [0.6, 0.0], [1.0, 0.0]]

    def test_a_cell_that_is_not_a_number_is_said_and_kept(self):
        from PySide6.QtWidgets import QTableWidgetItem
        from ogr_gui.i18n import tr
        s = self._settings("points", [[0.0, 1.0], [1.0, 0.0]])
        page = self._page(s)
        page.tbl_f.setItem(1, 1, QTableWidgetItem("zero"))
        assert page.lbl_f.text() == tr(
            "The points do not define a function: %s.") % tr(
            "they are not (x, f) pairs of numbers")
        page.apply()
        assert s.methods.interslice_points == [[0.0, 1.0], [1.0, "zero"]]

    def test_another_shape_keeps_the_points(self):
        s = self._settings("points", [[0.0, 1.0], [1.0, 0.0]])
        page = self._page(s)
        page.cbo_f.setCurrentIndex(page.cbo_f.findData("half_sine"))
        assert not page.tbl_f.isEnabled()
        page.apply()
        assert s.methods.interslice_function == "half_sine"
        assert s.methods.interslice_points == [[0.0, 1.0], [1.0, 0.0]]

    def test_what_the_window_writes_moves_the_number(self):
        """Rule 7, from the window: problem 25 with the points typed in the
        table gives the published GLE, the half sine does not."""
        p = _prandtl_slope()
        p.settings.methods.enabled_methods = ["gle_morgenstern_price"]
        page = self._page(p.settings)
        page.cbo_f.setCurrentIndex(page.cbo_f.findData("points"))
        for x, f in _F25:
            page._add_point_row(x, f)
        page.apply()
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        r = evaluate_surfaces(p, _surface25(), ["gle_morgenstern_price"],
                              allow_unconfigured=True)
        fos = r.results["gle_morgenstern_price"].fos
        assert abs(fos - _GLE25) / _GLE25 < 0.01, fos
