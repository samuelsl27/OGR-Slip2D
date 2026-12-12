# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D483 (v0.1.555): with a Focus Tangent, the Slope Search builds its circles
tangent to the line instead of drawing them at random and filtering them.

The invariant
-------------
The reference documents it in two places. With a Focus Object the Slope Search
does NOT use the Initial Angle at Toe to generate surfaces, and a Focus Tangent
generates circles tangent to the infinite line containing the drawn segment.
The two points of the Slope Search are generated within the Slope Limits (the
whole ground without them). Up to v0.1.554 OGR drew the Initial Angle and kept
the few circles that happened to fall within the focus tolerance: on bank
problem 78 case 1b, 2282 of 2810 removed, 128 valid, 1.458 against the
reference's 1.1405. Its toe-face frame also left no room for the deep
tangent circles, whose ends lie far apart.

Now the circle through the two ground points tangent to the line is built in
closed form (Apollonius' PPL problem). With the tangent present, the two
points are drawn over the Slope Limits.

The reference (rule 1)
----------------------
Two identities: every circle the construction returns passes through both
points and lies tangent to the line (to 1e-9 of the radius), and every circle
the search evaluates is tangent to the line. A control: a Slope Search without
focus draws exactly what it drew before (the switch changes nothing there).
The published comparison, 78 cases 1b/2b/3b within 0.1 % of the reference, is
in the bank. It is not reproduced here.

Model: the geometry of 78 case 1b (ground y = 30 up to the toe (90, 30), face
to (130, 80), crest to x = 240, floor y = 0), with a Focus Tangent along
y = 0.1, c = 10, phi = 25.
"""
from __future__ import annotations

import math

_LINE = ((33.0, 0.1), (175.0, 0.1))


def _model(focus=True):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.focus import FocusKind, FocusObject

    pts = [(0.0, 0.0), (240.0, 0.0), (240.0, 80.0), (130.0, 80.0),
           (90.0, 30.0), (0.0, 30.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D483")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Soil", unit_weight=18.0,
                            strength=MohrCoulomb(cohesion=10.0,
                                                 friction_angle=25.0))]
    p.resolve_regions()
    s = p.settings.search
    s.search_method = "slope"
    s.surface_type = "circular"
    s.num_surfaces = 200
    if focus:
        p.focus_objects = [FocusObject(kind=FocusKind.TANGENT,
                                       points=list(_LINE), tolerance=3.0)]
    p.settings.advanced.parallel_search = False
    return p


def _dist(cx, cy):
    from ogr_slip2d.search import SlopeSearch
    return SlopeSearch._distance_to_line(cx, cy, _LINE)


_RUN: dict = {}


def _run(focus=True):
    if focus not in _RUN:
        from ogr_slip2d.analysis_runner import build_search
        p = _model(focus)
        _RUN[focus] = build_search(p, "bishop_simplified").run(p)
    return _RUN[focus]


class TestTheConstruction:

    def test_through_both_points_and_tangent(self):
        from ogr_slip2d.search import SlopeSearch
        made = 0
        # with the centre above y = 80 and the line at y = 0.1, the two ends
        # must lie at least about 142 apart (30.0 to 80.0): these do
        for x1, y1, x2, y2 in ((36.8, 30.0, 211.0, 80.0),
                               (30.0, 30.0, 215.0, 80.0),
                               (20.0, 30.0, 190.0, 80.0),
                               (50.0, 30.0, 230.0, 80.0)):
            c = SlopeSearch._circle_two_points_tangent_line(
                x1, y1, x2, y2, _LINE)
            assert c is not None, (x1, x2)
            cx, cy, r = c
            made += 1
            assert abs(math.hypot(cx - x1, cy - y1) - r) <= 1e-9 * r
            assert abs(math.hypot(cx - x2, cy - y2) - r) <= 1e-9 * r
            assert abs(_dist(cx, cy) - r) <= 1e-9 * r
            assert cy >= max(y1, y2)
            assert min(x1, x2) <= cx <= max(x1, x2)
        assert made == 4

    def test_no_circle_when_the_line_separates_the_points(self):
        from ogr_slip2d.search import SlopeSearch
        assert SlopeSearch._circle_two_points_tangent_line(
            10.0, 30.0, 100.0, -5.0, _LINE) is None

    def test_no_circle_when_the_ends_are_too_close(self):
        # a circle through both tangent to y = 0.1 would have its centre
        # below the crest point: not a slip circle
        from ogr_slip2d.search import SlopeSearch
        assert SlopeSearch._circle_two_points_tangent_line(
            60.0, 30.0, 200.0, 80.0, _LINE) is None


class TestTheSearch:

    def test_every_evaluated_circle_is_tangent(self):
        r = _run()
        circles = [e.surface for e in r.all_evaluations()]
        assert circles
        for c in circles:
            assert abs(_dist(c.centre_x, c.centre_y) - c.radius) <= (
                1e-9 * c.radius), (c.centre_x, c.centre_y, c.radius)

    def test_nothing_is_left_for_the_filter(self):
        r = _run()
        assert r.focus_rejected == 0
        assert r.valid_count > 0
        assert r.critical is not None

    def test_a_search_without_focus_draws_what_it_drew(self):
        import ogr_slip2d.search as S
        from ogr_slip2d.analysis_runner import build_search
        new = _run(focus=False)
        was = S.SLOPE_TANGENT_GENERATES
        S.SLOPE_TANGENT_GENERATES = False
        try:
            p = _model(focus=False)
            old = build_search(p, "bishop_simplified").run(p)
        finally:
            S.SLOPE_TANGENT_GENERATES = was
        key = [(e.surface.centre_x, e.surface.centre_y, e.surface.radius,
                e.fos) for e in new.all_evaluations()]
        assert key == [(e.surface.centre_x, e.surface.centre_y,
                        e.surface.radius, e.fos)
                       for e in old.all_evaluations()]
