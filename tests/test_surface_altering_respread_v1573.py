# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.573 (D540) — Surface Altering offers, at the start of every pass, the
best surface with its control points spread evenly along its length
(``surface_altering.by_arc_length``, switch ``REDISTRIBUTE_EACH_PASS``).

The proportional moves of steps A and B compress the points between a fixed
point and a moving end; on verification problem 109 the start itself (the
Block Search critical, densified) carries two vertices 0.08 m apart. The
walk ended with points 0.10 m apart against 0.75 m on average, the dynamic
bounds of step C zero at half of them, and stopped at 1.5855 (+4.5 %)
whatever the budget.

The invariants:

* **against a published case (rule 1).** Problem 109 of the reference's
  slope stability verification manual (a gabion wall; Bishop 1.51702 on
  the reference's own optimised surface), from the start the project's
  Block Search gives, through the program's door with the project's own
  Optimize settings (4000 evaluations): the MEDIAN over seven starts moved
  1e-10 m from it is within 3 % of the reference;
* rule 7: the switch is read where it acts (the respread is offered once
  per pass when on, never when off), and on and off end on different
  numbers;
* the respread itself: same ends, same number of points, every point on the
  polyline, equal spacing along it, and an evenly spaced polyline comes back
  as it is.

WHY A MEDIAN, AND WHY 3 % (2026-12-16). Until then the first test asserted
1 % on ONE start, and failed on the Linux runners of OGR-Core's CI (1.684373)
while passing here (1.522594) with the same libraries, the same Slip2D and a
core that changes nothing numeric. The walk is chaotic: moving the start
1e-12 m changes the end (on this machine 1.679197 for one such start, the
Linux figure), so the last bit of a floating-point operation that differs
from one CPU to another is enough. Measured over 7 starts moved 1e-10 m and
three different 1e-12 backgrounds standing in for other machines: the
median is +0.98 to +2.21 % with the switch on, single starts up to +13 %
(`_auditoria/P11c/d540_sensibilidad_109.*` and `d540_conjunto_109.*` of the
verification bank). With the switch off the median is +1.88 to +2.85 %, so
the margin against the reference does NOT tell the switch apart: the
switch's own test is the rule-7 one, which does not depend on rounding.
The +0.37 % (on) and +4.5 % (off) this header gave before were the luck of
the one start.

The model is the bank's ``02_Slide2_Problema109/modelo.ogr``, written out
here, with its settings that differ from the defaults.

Cost: nine Surface Altering runs of 4000 evaluations and two of 200 on a
50-slice model, about 90 s on the development laptop. Over 5 s because it
validates against the reference (rule 1), and a median needs the runs.
"""
from __future__ import annotations

import math

_REF109 = 1.51702

_EXT = [(30.0, 0.0), (30.0, 7.0), (30.0, 9.0), (18.0, 9.0),
        (17.8608268990399, 8.00973193125843), (16.8705588302984, 8.14890503221849),
        (16.7313857293383, 7.15863696347692), (15.7411176605967, 7.29781006443699),
        (15.6019445596367, 6.30754199569542), (14.6116764908951, 6.44671509665548),
        (14.472503389935, 5.45644702791391), (0.0, 5.45644702791391), (0.0, 0.0)]
_CONTACTS = [
    [(18.5727487658614, 5.89002269281522), (18.7119218668214, 6.88029076155679),
     (18.8510949677815, 7.87055883029837), (18.9902680687416, 8.86082689903994),
     (18.0, 9.0)],
    [(16.4530395274181, 5.17810082599378), (17.4433075961597, 5.03892772503371),
     (18.4335756649013, 4.89975462407365), (18.5727487658614, 5.89002269281522)],
    [(0.0, 0.0), (16.4530395274181, 5.17810082599378)],
    [(14.472503389935, 5.45644702791391), (15.4627714586766, 5.31727392695384),
     (16.4530395274181, 5.17810082599378)],
    [(30.0, 7.0), (18.5727487658614, 5.89002269281522)],
]
_BLOCKS = [
    [(17.8608268990399, 8.00973193125843), (18.8510949677815, 7.87055883029837)],
    [(18.7119218668214, 6.88029076155679), (16.7313857293383, 7.15863696347692)],
    [(15.6019445596367, 6.30754199569542), (18.5727487658614, 5.89002269281522)],
]
#: name: (unit weight, c, phi, a point inside each of its regions)
_SOILS = {
    "Soil #1": (21.0, 5.0, 30.0, [(23.9824, 7.6993), (5.6915, 3.623)]),
    "Soil #2": (20.0, 0.0, 25.0, [(19.341, 2.6668)]),
    "Gabion": (23.0, 59.7, 42.0, [(17.1569, 6.5939)]),
}
#: the critical surface of the project's Block Search (Bishop 4.94077)
_START = [(14.476707727404916, 5.486362443450031),
          (18.437774105266193, 5.908992144278943),
          (18.51470536229544, 5.898180161201348),
          (23.402232745252128, 9.0)]


def _model():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection

    def pl(pts, closed=False):
        return Polyline([Vertex(x, y) for x, y in pts], closed=closed)

    p = Project("109")
    p.add_boundary(Boundary(polyline=pl(_EXT, True),
                            btype=BoundaryType.EXTERNAL))
    for line in _CONTACTS:
        p.add_boundary(Boundary(polyline=pl(line),
                                btype=BoundaryType.MATERIAL))
    for line in _BLOCKS:
        p.add_boundary(Boundary(polyline=pl(line),
                                btype=BoundaryType.BLOCK_SEARCH_OBJECT))
    mats = [Material(name=n, unit_weight=g, sat_unit_weight=g,
                     strength=MohrCoulomb(cohesion=c, friction_angle=phi))
            for n, (g, c, phi, _pts) in _SOILS.items()]
    p.materials = mats
    for m, (_g, _c, _phi, pts) in zip(mats, _SOILS.values()):
        for x, y in pts:
            p.assign_material_at(x, y, m.id)
    s = p.settings
    s.units.failure_direction = FailureDirection.RIGHT_TO_LEFT
    s.methods.enabled_methods = ["bishop_simplified"]
    s.methods.num_slices = 50
    s.methods.tolerance = 1e-4
    s.methods.max_iterations = 75
    se = s.search
    se.surface_type, se.search_method = "non_circular", "block"
    se.block_multiple_groups = True
    se.block_left_end_angle_deg, se.block_right_end_angle_deg = 225.0, -45.0
    se.optimize_enabled = True
    se.optimize_max_concave_angle_deg = 2.0
    se.optimize_technique = "surface_altering"
    return p


#: the starts of the median: ``_START`` moved up to 1e-10 m, each
#: coordinate by its own fixed draw (seeds 0 to 6)
_N_STARTS = 7
_SHIFT = 1e-10


def _moved_start(seed):
    import random
    r = random.Random(seed)
    return [(x + _SHIFT * r.uniform(-1, 1), y + _SHIFT * r.uniform(-1, 1))
            for x, y in _START]


def _optimise(on, max_iterations=None, start=None):
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d import surface_altering as SA
    from ogr_slip2d.analysis_runner import run_configured_optimization
    from ogr_slip2d.surface import SlipSurface
    saved = SA.REDISTRIBUTE_EACH_PASS
    SA.REDISTRIBUTE_EACH_PASS = on
    try:
        start = SlipSurface(polyline=Polyline(
            [Vertex(x, y) for x, y in (start or _START)]))
        _sup, res, _rep, _f, _w = run_configured_optimization(
            _model(), "bishop_simplified", start,
            max_iterations=max_iterations)
        return res.fos
    finally:
        SA.REDISTRIBUTE_EACH_PASS = saved


class TestAgainstTheReference:

    def test_problem_109_median_within_three_percent(self):
        import statistics
        runs = [_optimise(True, start=_moved_start(s))
                for s in range(_N_STARTS)]
        median = statistics.median(runs)
        assert abs(median - _REF109) / _REF109 < 0.03, (median, runs)


class TestTheSwitch:

    def test_the_respread_is_offered_only_when_on(self):
        """Rule 7 where the switch acts, independent of rounding: once per
        pass when on, never when off."""
        from ogr_slip2d import surface_altering as SA
        real, calls = SA.by_arc_length, []

        def spy(pts):
            calls.append(len(pts))
            return real(pts)
        SA.by_arc_length = spy
        try:
            _optimise(True, 200)
            on = len(calls)
            del calls[:]
            _optimise(False, 200)
            off = len(calls)
        finally:
            SA.by_arc_length = real
        assert on > 0 and off == 0, (on, off)

    def test_the_switch_moves_the_number(self):
        """Rule 7: on and off end on different numbers (1.5663 and 1.5970
        here with 1000 evaluations, 2.1096 and 1.6095 on a Linux runner; the
        ORDER is rounding luck, see the header, the difference is not)."""
        on, off = _optimise(True, 1000), _optimise(False, 1000)
        assert abs(on - off) > 1e-4, (on, off)


class TestTheRespread:

    _PTS = [(0.0, 10.0), (1.0, 8.0), (1.1, 7.8), (1.2, 7.6), (6.0, 2.0),
            (12.0, 3.0), (12.5, 4.0)]

    def test_ends_count_and_spacing(self):
        from ogr_slip2d.surface_altering import by_arc_length
        out = by_arc_length(self._PTS)
        assert len(out) == len(self._PTS)
        assert out[0] == self._PTS[0] and out[-1] == self._PTS[-1]
        chords = [math.dist(a, b) for a, b in zip(out, out[1:])]
        total = sum(math.dist(a, b) for a, b in zip(self._PTS, self._PTS[1:]))
        # equal along the ORIGINAL length: the chords of the new polyline
        # are at most that, and equal where no corner is cut
        assert all(c <= total / (len(out) - 1) + 1e-12 for c in chords)
        assert x_increasing(out)

    def test_every_point_on_the_polyline(self):
        from ogr_slip2d.surface_altering import by_arc_length
        for x, y in by_arc_length(self._PTS):
            assert min(_distance_to_segment((x, y), a, b)
                       for a, b in zip(self._PTS, self._PTS[1:])) < 1e-12

    def test_an_even_polyline_comes_back(self):
        from ogr_slip2d.surface_altering import by_arc_length
        even = [(float(i), 0.5 * i) for i in range(6)]
        out = by_arc_length(even)
        assert all(math.dist(a, b) < 1e-12 for a, b in zip(out, even))


def x_increasing(pts):
    return all(b[0] > a[0] for a, b in zip(pts, pts[1:]))


def _distance_to_segment(p, a, b):
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    t = max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy)
                     / (dx * dx + dy * dy)))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)
