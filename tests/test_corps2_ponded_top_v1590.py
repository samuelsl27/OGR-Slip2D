# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.590 -- Corps of Engineers #2 takes the inclination of the TOP of each
slice, and where water stands on the slope that top is the water's free
surface: max(ground, ponded level) at both sides (defect D544, cause H2,
``modified_swedish.CORPS2_PONDED_TOP``).

WHY. The side forces of this family are total by default, and under a
reservoir the total force on a vertical side is mostly the water's, which
is horizontal; inclining it with the submerged ground invents a vertical
component the base has to carry. On the reference's circle of bank problem
099_3 (Duncan-Wright-Wong with this method) the rule reproduces the
reference's stage-2 strength of every slice to the tenth of a kPa, and its
inclinations on the submerged boundaries; the factor goes from -1.12 to
-0.47 % (``_auditoria/P11d/d544_993c.py`` and ``d544_h2_ab.py`` of the
bank, which is outside the repository).

WHAT IS PINNED.

1. **An identity (rule 1).** With the slope entirely under water every top
   is the horizontal water surface, so theta = 0 on every boundary, and a
   force-equilibrium method with horizontal side forces IS Janbu's
   simplified method (Janbu 1954, 1973; Duncan, Wright & Brandon 2014,
   6.4): the two factors agree to the tolerance of their solvers. With the
   ground's inclination the total-force method could not even bracket the
   root on this slope (it returned the top of its grid, 5.0).
2. **A dry slope does not move a bit**, with the switch on or off.
3. **Rule 7:** on a partly submerged slope the switch moves the factor, and
   the submerged boundaries are horizontal.

Six single-circle analyses, well under a second.
"""
from __future__ import annotations

import math

CIRCLE = (24.0, 17.0, 13.0)        # on the left face of the embankment


def _embankment(water_y):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project
    ext = Polyline(vertices=[
        Vertex(0, -10.0), Vertex(60, -10.0), Vertex(60, 0), Vertex(40, 0),
        Vertex(30, 10), Vertex(20, 0), Vertex(0, 0)], closed=True)
    ext.ensure_ccw()
    p = Project("corps2-ponded")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    if water_y is not None:
        p.add_boundary(Boundary(
            polyline=Polyline(vertices=[Vertex(-1, water_y),
                                        Vertex(61, water_y)], closed=False),
            btype=BoundaryType.WATER_TABLE))
    p.materials = [Material(
        name="S", unit_weight=19, sat_unit_weight=20,
        strength=MohrCoulomb(cohesion=8.0, friction_angle=28.0),
        pore_pressure=PorePressureType.WATER_TABLE)]
    p.settings.methods.interslice_forces = "total"
    return p


def _evaluate(p, method_id="corps_engineers_2"):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    return GridSearch(method=build_method(p, method_id, 30), num_slices=30,
                      min_area=0.0).evaluate_circle(
        p, SlipCircle(centre_x=CIRCLE[0], centre_y=CIRCLE[1],
                      radius=CIRCLE[2]))


class _Switch:
    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d.methods import modified_swedish as ms
        self.old = ms.CORPS2_PONDED_TOP
        ms.CORPS2_PONDED_TOP = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d.methods import modified_swedish as ms
        ms.CORPS2_PONDED_TOP = self.old


class TestTheSubmergedSlope:

    def test_under_water_corps_2_is_janbus_simplified_method(self):
        p = _embankment(14.0)              # 4 m over the crest
        with _Switch(True):
            res = _evaluate(p)
        janbu = _evaluate(p, "janbu_simplified")
        assert res.is_valid and janbu.is_valid
        assert all(r == 0.0 for r in res.details["boundary_ratios"])
        assert math.isclose(res.fos, janbu.fos, rel_tol=1e-4), (
            res.fos, janbu.fos)

    def test_with_the_ground_it_did_not_bracket(self):
        with _Switch(False):
            res = _evaluate(_embankment(14.0))
        assert res.fos == 5.0 or not res.is_valid, res.fos


class TestTheSwitch:

    def test_a_dry_slope_does_not_move_a_bit(self):
        with _Switch(False):
            off = _evaluate(_embankment(None)).fos
        with _Switch(True):
            on = _evaluate(_embankment(None)).fos
        assert on == off

    def test_a_partly_submerged_slope_moves(self):
        p = _embankment(5.0)
        with _Switch(False):
            off = _evaluate(p)
        with _Switch(True):
            on = _evaluate(p)
        assert abs(on.fos / off.fos - 1.0) > 0.003, (on.fos, off.fos)
        # the boundaries whose ground is under the 5 m level are horizontal
        slices = on.slices.slices
        xs = [s.base_x_left for s in slices] + [slices[-1].base_x_right]
        tops = [s.top_y_left for s in slices] + [slices[-1].top_y_right]
        ratios = on.details["boundary_ratios"]
        wet = [i for i in range(1, len(xs) - 1)
               if tops[i - 1] < 5.0 and tops[i] < 5.0 and tops[i + 1] < 5.0]
        assert wet
        assert all(ratios[i] == 0.0 for i in wet), [ratios[i] for i in wet]
