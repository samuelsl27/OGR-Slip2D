# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D479 (v0.1.558): with a Focus Tangent, the Grid Search generates the one
circle tangent to the line at each centre. It used to sweep the radius bracket
and filter.

The invariant
-------------
The reference documents it (Focus Tangent): "For each grid slip center, only
ONE circle, tangent to the line, can be generated. The Radius Increment is
therefore NOT APPLICABLE", and the line is extended to an infinite one. With a
Focus Object the Slope Limits are a filter and do not generate the radii
(Focus Search). Up to v0.1.557 OGR swept ``radius_increment + 1`` radii per
centre and kept those within the focus tolerance of the line. A circle a whole
tolerance off the line passed; the one exactly tangent at a given centre was
generated only by chance.

The reference (rule 1)
----------------------
Identities, no measured number:

* every circle the search evaluates is tangent to the infinite line, to 1e-9
  of its radius;
* the population is one circle per centre: ``attempts`` and
  ``nominal_circles`` are (nx+1)(ny+1), and the focus has nothing to reject;
* a Grid Search with no focus, or with a second focus object, generates what
  it generated before (the switch changes nothing there);
* with the switch off, the old sweep and filter come back (rule 7).

Model: the geometry of 78 case 1b (as in ``test_slope_tangent_focus_v1555``),
with a Focus Tangent along y = 0.1.
"""
from __future__ import annotations

_LINE = ((33.0, 0.1), (175.0, 0.1))
_NX, _NY, _RINC = 6, 5, 8


def _model(focus="tangent"):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.focus import FocusKind, FocusObject

    pts = [(0.0, 0.0), (240.0, 0.0), (240.0, 80.0), (130.0, 80.0),
           (90.0, 30.0), (0.0, 30.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D479")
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
    if focus in ("tangent", "two"):
        fos.append(FocusObject(kind=FocusKind.TANGENT, points=list(_LINE),
                               tolerance=3.0))
    if focus == "two":
        fos.append(FocusObject(kind=FocusKind.POINT, points=[(90.0, 30.0)],
                               tolerance=3.0))
    p.focus_objects = fos
    p.settings.advanced.parallel_search = False
    return p


def _dist(cx, cy):
    from ogr_slip2d.search import _distance_to_line
    return _distance_to_line(cx, cy, _LINE)


def _run(focus="tangent", generates=True):
    import ogr_slip2d.search as S
    from ogr_slip2d.analysis_runner import build_search
    was = S.GRID_TANGENT_GENERATES
    S.GRID_TANGENT_GENERATES = generates
    try:
        p = _model(focus)
        search = build_search(p, "bishop_simplified")
        # the nominal count is read while the switch is as asked
        return search.nominal_circles(), search.run(p)
    finally:
        S.GRID_TANGENT_GENERATES = was


_TANGENT = {}


def _tangent_run():
    if not _TANGENT:
        _TANGENT["run"] = _run()
    return _TANGENT["run"]


def _key(res):
    return [(e.surface.centre_x, e.surface.centre_y, e.surface.radius, e.fos)
            for e in res.all_evaluations()]


class TestOneTangentCirclePerCentre:

    def test_every_evaluated_circle_is_tangent(self):
        _s, r = _tangent_run()
        circles = [e.surface for e in r.all_evaluations()]
        assert circles
        for c in circles:
            assert abs(_dist(c.centre_x, c.centre_y) - c.radius) <= (
                1e-9 * c.radius), (c.centre_x, c.centre_y, c.radius)

    def test_the_population_is_one_circle_per_centre(self):
        nominal, r = _tangent_run()
        centres = (_NX + 1) * (_NY + 1)
        assert nominal == centres
        assert r.attempts == centres
        assert r.focus_rejected == 0
        assert r.valid_count + r.invalid_count == centres
        assert r.valid_count > 0 and r.critical is not None


class TestWhatDoesNotChange:

    def test_a_grid_without_focus_draws_what_it_drew(self):
        _s, new = _run(focus=None)
        _s, old = _run(focus=None, generates=False)
        assert _key(new) == _key(old)

    def test_two_focus_objects_keep_the_filter(self):
        nominal, new = _run(focus="two")
        _n, old = _run(focus="two", generates=False)
        assert _key(new) == _key(old)
        assert nominal == (_NX + 1) * (_NY + 1) * (_RINC + 1)

    def test_the_switch_brings_back_the_sweep(self):
        # Rule 7: off, the bracket is swept and the focus filters.
        nominal, r = _run(generates=False)
        assert nominal == (_NX + 1) * (_NY + 1) * (_RINC + 1)
        assert r.attempts == (_NX + 1) * (_NY + 1) * (_RINC + 1)
        assert r.focus_rejected > 0
