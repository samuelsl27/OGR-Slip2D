# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The Grid Search radius inset past 10 intervals, against the reference's
own generated radii (D499, v0.1.548).

WHAT INVARIANT THIS PROTECTS. ``test_grid_radius_rule_v188`` fixes which
circles a Grid Search generates, but only with Radius Increment 1 and 10:
those are the increments the reference experiment was run with. Both fall
on the flat part of the inset rule, so from v0.1.88 to v0.1.547 the engine trimmed
5 % off each end of the bracket whatever the number of radii asked for —
and a bank model run at 25 or 60 intervals sampled a population the
reference never generated, up to 1.9 m off at the ends. This file pins the
other part: from 11 intervals up the inset is ``0.51 / rinc``.

WHERE THE NUMBERS COME FROM. Not from this program. The two geometries of
``referencias/Ejemplos/00_2026_08_17_Test_Regla_radios`` (Ej_1 failing
left to right, Ej_2 right to left) were copied and re-run in the reference
with Radius Increment 11, 25 and 60 on small grids
(``RS2_Verification Manuals/_auditoria/prueba_d499``); every radius below
was READ from the copies' ``.s01`` result files, which list each circle as
``(r, yleft, x1, y1, x2, y2, yright, fs..., b1)``. Over all 102 centres of
the six copies the rule agrees to 6e-14; the old constant missed by up to
1.9 m. The centre coordinates are the ones the reference printed, at its
own precision.

Geometry is built in code, not loaded from ``referencias/``: the suite has
to run from a clean checkout.

Author: Samuel Sáez López (UPCT)
"""
from __future__ import annotations

# ----------------------------------------------------------------------
# (rinc, centre) -> (index, radius) for the first, middle and last circle.
EJ1_RADII = {
    (11, (84.0, 66.0)): ((0, 36.2458246707618), (6, 45.7506871329175),
                         (11, 53.6714058513805)),
    (11, (88.0, 70.5)): ((0, 42.0269031160824), (6, 49.0839523549701),
                         (11, 54.9648267207099)),
    (25, (84.0, 66.0)): ((0, 35.7471527283585), (13, 45.3270737623797),
                         (25, 54.1700777937838)),
    (25, (86.0, 68.25)): ((0, 38.700277539949), (13, 47.0068566057395),
                          (25, 54.6744680510847)),
    (60, (84.0, 66.0)): ((0, 35.518594754757), (30, 44.9586152610712),
                         (60, 54.3986357673853)),
    (60, (88.0, 70.5)): ((0, 41.4869587091357), (30, 48.4958649183961),
                         (60, 55.5047711276565)),
}

EJ2_RADII = {
    (11, (-3.333333, 87.631579)): ((0, 54.6630295077704),
                                   (6, 64.7788546428554),
                                   (11, 73.2087089220929)),
    # Nearest point of the profile is the VERTEX (40, 55) here.
    (11, (12.380952, 87.631579)): ((0, 44.7063025628746),
                                   (6, 65.5788322065284),
                                   (11, 82.9726069095732)),
    (25, (4.5238095, 74.473684)): ((0, 39.4981547194461),
                                   (13, 55.2129274134478),
                                   (25, 69.7188714386801)),
    (25, (12.380952, 61.315789)): ((0, 24.9299672601793),
                                   (13, 47.7765703096102),
                                   (25, 68.8657423552388)),
    (60, (-3.333333, 61.315789)): ((0, 31.5273060374614),
                                   (30, 43.7579676741993),
                                   (60, 55.9886293109371)),
    (60, (8.45238075, 87.631579)): ((0, 45.6999497572107),
                                    (30, 63.7369127853702),
                                    (60, 81.7738758135297)),
}

TOL = 1e-9


# ----------------------------------------------------------------------
def _project(vertices, name):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.project import Project
    ext = Polyline(vertices=[Vertex(x, y) for x, y in vertices], closed=True)
    ext.ensure_ccw()
    p = Project(name)
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    return p


def _ej1():
    """Ground profile (0,50) (50,50) (75,25) (120,25)."""
    return _project([(120, 0), (120, 25), (75, 25), (50, 50), (0, 50),
                     (0, 30), (0, 20), (0, 0)], "ej1-geometry")


def _ej2():
    """Ground profile (-50,30) (15,30) (40,55) (55,55) (70,70) (100,70)."""
    return _project([(0, 0), (100, 0), (100, 70), (70, 70), (55, 55),
                     (40, 55), (15, 30), (-50, 30), (-50, 0)],
                    "ej2-geometry")


def _searcher(rinc):
    from ogr_slip2d import BishopSimplified
    from ogr_slip2d.search import GridSearch
    return GridSearch(method=BishopSimplified(), min_radius=0.0,
                      radius_increment=rinc)


def _check(project, table):
    for (rinc, (xc, yc)), circles in table.items():
        gs = _searcher(rinc)
        r_min, r_max = gs._radius_bracket(xc, yc, gs._slope_surface(project))
        for k, r_ref in circles:
            r = gs._grid_radius(r_min, r_max, k, rinc + 1)
            assert abs(r - r_ref) < TOL, (rinc, (xc, yc), k, r, r_ref)


# ----------------------------------------------------------------------
class TestInsetPastTenIntervals:

    def test_ej1_radii_match_the_reference(self):
        _check(_ej1(), EJ1_RADII)

    def test_ej2_radii_match_the_reference(self):
        _check(_ej2(), EJ2_RADII)

    def test_the_rule_is_flat_up_to_ten_and_falls_past_it(self):
        """1 and 10 — the increments of the v0.1.88 experiment — keep the
        constant 5 %, which is why that experiment could not see this."""
        for rinc in (1, 2, 5, 10):
            assert _searcher(rinc)._radius_inset() == 0.05
        for rinc in (11, 25, 60, 100):
            assert _searcher(rinc)._radius_inset() == 0.51 / rinc

    def test_radius_increment_moves_the_bracket_ends(self):
        """Rule 7, and the regression itself: with the constant inset the
        ends at 60 intervals were those of 10, about 0.8 m inside the
        reference's first radius at this centre."""
        p = _ej1()
        xc, yc = 84.0, 66.0
        ten = _searcher(10)
        sixty = _searcher(60)
        b10 = ten._radius_bracket(xc, yc, ten._slope_surface(p))
        b60 = sixty._radius_bracket(xc, yc, sixty._slope_surface(p))
        assert b60[0] < b10[0] - 0.5 and b60[1] > b10[1] + 0.5
        # Same d_min and d_max underneath: only the trim differs.
        mid10 = 0.5 * (b10[0] + b10[1])
        mid60 = 0.5 * (b60[0] + b60[1])
        assert abs(mid10 - mid60) < 1e-12
