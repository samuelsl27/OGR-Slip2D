# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D551 (v0.1.575): with a Focus Point, the Grid Search generates the one circle
through the point at each centre. It used to sweep the radius bracket and
keep the radii within the focus tolerance of the point.

The invariant
-------------
The reference documents it (Focus Point): only one circle, the one through
the point, is generated per grid centre, and the Radius Increment does not
apply. Up to v0.1.574 OGR swept ``radius_increment + 1`` radii per centre and
kept those within the tolerance; where the bracket was narrow none came near
the point. On bank problem 037 the bracket of the node nearest the
reference's centre collapsed to one radius 2.15 from the one through the
point, and the search stayed at +12.5 %.

The reference (rule 1)
----------------------
Identities, no measured number:

* every circle the search evaluates passes through the point, to 1e-9 of its
  radius;
* the population is one circle per centre: ``attempts`` and
  ``nominal_circles`` are (nx+1)(ny+1), and the focus has nothing to reject;
* the critical circle is the minimum of the circles through the point,
  evaluated one by one outside the search;
* a Grid Search with a second focus object generates what it generated
  before (the switch changes nothing there);
* with the switch off, the old sweep and filter come back (rule 7).

Model: the slope of ``test_grid_tangent_focus_v1558`` with a Focus Point at
the toe (90, 30), the reference's own example of the option.
"""
from __future__ import annotations

import math

_POINT = (90.0, 30.0)
_NX, _NY, _RINC = 6, 5, 8


def _model(focus="point"):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.focus import FocusKind, FocusObject

    pts = [(0.0, 0.0), (240.0, 0.0), (240.0, 80.0), (130.0, 80.0),
           (90.0, 30.0), (0.0, 30.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D551")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Soil", unit_weight=18.0,
                            strength=MohrCoulomb(cohesion=10.0,
                                                 friction_angle=25.0))]
    p.resolve_regions()
    s = p.settings.search
    s.search_method = "grid"
    s.surface_type = "circular"
    s.grid_x_min, s.grid_x_max = 80.0, 160.0
    s.grid_y_min, s.grid_y_max = 120.0, 200.0
    s.grid_nx, s.grid_ny = _NX, _NY
    s.radius_increment = _RINC
    fos = []
    if focus in ("point", "two"):
        fos.append(FocusObject(kind=FocusKind.POINT, points=[_POINT],
                               tolerance=0.5))
    if focus == "two":
        fos.append(FocusObject(kind=FocusKind.LINE,
                               points=[(60.0, 10.0), (200.0, 10.0)]))
    p.focus_objects = fos
    p.settings.advanced.parallel_search = False
    return p


def _run(focus="point", generates=True):
    import ogr_slip2d.search as S
    from ogr_slip2d.analysis_runner import build_search
    was = S.GRID_POINT_GENERATES
    S.GRID_POINT_GENERATES = generates
    try:
        p = _model(focus)
        search = build_search(p, "bishop_simplified")
        # the nominal count is read while the switch is as asked
        return p, search, search.nominal_circles(), search.run(p)
    finally:
        S.GRID_POINT_GENERATES = was


_POINT_RUN = {}


def _point_run():
    if not _POINT_RUN:
        _POINT_RUN["run"] = _run()
    return _POINT_RUN["run"]


def _key(res):
    return [(e.surface.centre_x, e.surface.centre_y, e.surface.radius, e.fos)
            for e in res.all_evaluations()]


class TestOneCircleThroughThePointPerCentre:

    def test_every_evaluated_circle_passes_through_the_point(self):
        _p, _s, _n, r = _point_run()
        circles = [e.surface for e in r.all_evaluations()]
        assert circles
        for c in circles:
            d = math.hypot(c.centre_x - _POINT[0], c.centre_y - _POINT[1])
            assert abs(d - c.radius) <= 1e-9 * c.radius, (
                c.centre_x, c.centre_y, c.radius)

    def test_the_population_is_one_circle_per_centre(self):
        _p, _s, nominal, r = _point_run()
        centres = (_NX + 1) * (_NY + 1)
        assert nominal == centres
        assert r.attempts == centres
        assert r.focus_rejected == 0
        assert r.valid_count + r.invalid_count == centres
        assert r.valid_count > 0 and r.critical is not None

    def test_the_critical_is_the_least_circle_through_the_point(self):
        from ogr_slip2d.surface import SlipCircle
        p, search, _n, r = _point_run()
        best = math.inf
        for e in r.all_evaluations():
            c = e.surface
            one = search.evaluate_circle(p, SlipCircle(
                centre_x=c.centre_x, centre_y=c.centre_y,
                radius=math.hypot(c.centre_x - _POINT[0],
                                  c.centre_y - _POINT[1])))
            if one is not None and one.is_valid:
                best = min(best, one.fos)
        assert abs(r.critical.fos - best) <= 1e-9 * best, (r.critical.fos,
                                                           best)


class TestWhatDoesNotChange:

    def test_two_focus_objects_keep_the_filter(self):
        _p, _s, nominal, new = _run(focus="two")
        _p, _s, _n, old = _run(focus="two", generates=False)
        assert _key(new) == _key(old)
        assert nominal == (_NX + 1) * (_NY + 1) * (_RINC + 1)

    def test_the_switch_brings_back_the_sweep(self):
        # Rule 7: off, the bracket is swept and the focus filters.
        _p, _s, nominal, r = _run(generates=False)
        assert nominal == (_NX + 1) * (_NY + 1) * (_RINC + 1)
        assert r.attempts == (_NX + 1) * (_NY + 1) * (_RINC + 1)
        assert r.focus_rejected > 0
