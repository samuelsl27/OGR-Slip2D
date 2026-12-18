# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.584 (D544) -- a user angle for the interslice forces of Corps of
Engineers #1 (``settings.advanced.corps1_interslice_angle_deg``, OGR-Core
0.2.32), in place of the chord.

WHAT INVARIANT THIS PROTECTS.

1. **The published example (rule 1).** USACE EM 1110-2-1902 (2003), Appendix
   G, Section G-5, p. G-9: the 1970 rapid-drawdown procedure with the
   Modified Swedish Method and "an interslice force inclination of 19.4
   degrees measured from the horizontal", the average embankment slope
   (2.84:1); summary G-8: F = 1.35. The twelve slices of its Figure G-9,
   driven through the method with the setting at 19.4, close at 1.358
   (+0.6 %, the rounding of the printed table; ``test_modified_swedish_v198``
   pins the recursion itself on the same table).
2. **The sense.** The value is the embankment's inclination, positive, and
   the method mirrors it with the direction of failure, as it does the
   chord: a mass sliding towards -x takes +theta, one towards +x takes
   -theta. A circle on the left face of a symmetric embankment and its
   mirror on the right face give the same factor with the setting.
3. **Rule 7.** The setting moves the factor; None is the chord, bit for bit;
   the module switch off is the chord; ``build_method`` hands it to the
   method; the analysis refuses an angle the core's rule refuses.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

EM_ANGLE = 19.4                # EM 1110-2-1902, G-9
EM_F = 1.35                    # EM 1110-2-1902, G-8, example 1


def _corps1(angle):
    from ogr_slip2d.methods import CorpsOfEngineers1
    return CorpsOfEngineers1(interslice_angle_deg=angle)


class TestTheManualsExample:

    def test_g9_closes_at_the_published_factor(self):
        from test_modified_swedish_v198 import EM_G9, _em_slices, _engine
        method = _corps1(EM_ANGLE)
        slist, _ = _em_slices(EM_G9, False)
        method._slide_sign = 1.0     # the table's bases rise to the right
        theta_true = method._theta_angles(slist)
        assert all(math.isclose(t, math.radians(EM_ANGLE))
                   for t in theta_true)
        # the frame the manual marches in: mirrored, as _em_context does
        alpha_n = [-s.base_angle for s in slist]
        theta = [-t for t in theta_true]
        n = len(slist)

        def closure(F):
            return _engine()._march(slist, theta, alpha_n, 0.0, 0.0, F,
                                    h_water=[0.0] * n,
                                    v_support=[0.0] * n)[-1]

        lo, hi = 0.5, 6.0
        f_lo = closure(lo)
        for _ in range(200):
            mid = 0.5 * (lo + hi)
            f_mid = closure(mid)
            if f_lo * f_mid <= 0:
                hi = mid
            else:
                lo, f_lo = mid, f_mid
        F = 0.5 * (lo + hi)
        assert abs(F - EM_F) <= 0.01 * EM_F, F


def _embankment():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    ext = Polyline(vertices=[
        Vertex(0, -10.0), Vertex(60, -10.0), Vertex(60, 0), Vertex(40, 0),
        Vertex(30, 10), Vertex(20, 0), Vertex(0, 0)], closed=True)
    ext.ensure_ccw()
    p = Project("corps1-angle")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=19,
                            strength=MohrCoulomb(cohesion=8.0,
                                                 friction_angle=28.0))]
    return p


LEFT_FACE = (24.0, 17.0, 13.0)          # slides towards -x
RIGHT_FACE = (36.0, 17.0, 13.0)         # its mirror, towards +x


def _evaluate(p, circle):
    from ogr_slip2d import failure_direction as fd
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    old = fd.AGAINST_DIRECTION_INVALID      # both faces in one model
    fd.AGAINST_DIRECTION_INVALID = False
    try:
        met = build_method(p, "corps_engineers_1", 30)
        return GridSearch(method=met, num_slices=30, min_area=0.0) \
            .evaluate_circle(p, SlipCircle(centre_x=circle[0],
                                           centre_y=circle[1],
                                           radius=circle[2]))
    finally:
        fd.AGAINST_DIRECTION_INVALID = old


class TestTheSense:

    def test_mirror_surfaces_give_the_same_factor(self):
        p = _embankment()
        p.settings.advanced.corps1_interslice_angle_deg = 25.0
        a, b = _evaluate(p, LEFT_FACE), _evaluate(p, RIGHT_FACE)
        assert a.is_valid and b.is_valid
        assert a.details["slide_sign"] == -b.details["slide_sign"]
        assert abs(a.fos - b.fos) <= 1e-9 * a.fos, (a.fos, b.fos)

    def test_the_published_ratios_carry_the_sign_of_the_sense(self):
        p = _embankment()
        p.settings.advanced.corps1_interslice_angle_deg = 25.0
        a, b = _evaluate(p, LEFT_FACE), _evaluate(p, RIGHT_FACE)
        t = math.tan(math.radians(25.0))
        assert all(math.isclose(r, t) for r in a.details["boundary_ratios"])
        assert all(math.isclose(r, -t) for r in b.details["boundary_ratios"])


class TestTheSettingMovesTheNumber:

    def test_an_angle_moves_the_factor(self):
        p = _embankment()
        chord = _evaluate(p, LEFT_FACE).fos
        p.settings.advanced.corps1_interslice_angle_deg = 5.0
        flat = _evaluate(p, LEFT_FACE).fos
        p.settings.advanced.corps1_interslice_angle_deg = 40.0
        steep = _evaluate(p, LEFT_FACE).fos
        assert flat < chord < steep, (flat, chord, steep)

    def test_none_is_the_chord_and_so_is_the_switch_off(self):
        from ogr_slip2d.methods import modified_swedish as ms
        p = _embankment()
        chord = _evaluate(p, LEFT_FACE).fos
        p.settings.advanced.corps1_interslice_angle_deg = 25.0
        old = ms.USER_ANGLE_FOR_CORPS1
        ms.USER_ANGLE_FOR_CORPS1 = False
        try:
            off = _evaluate(p, LEFT_FACE).fos
        finally:
            ms.USER_ANGLE_FOR_CORPS1 = old
        assert off == chord

    def test_build_method_hands_it_over(self):
        from ogr_slip2d.analysis_runner import build_method
        p = _embankment()
        p.settings.advanced.corps1_interslice_angle_deg = 19.4
        met = build_method(p, "corps_engineers_1", 30)
        assert getattr(met, "interslice_angle_deg", None) == 19.4 or \
            getattr(getattr(met, "inner", None), "interslice_angle_deg",
                    None) == 19.4

    def test_the_analysis_refuses_a_right_angle(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        p = _embankment()
        p.settings.advanced.corps1_interslice_angle_deg = 90.0
        said = " ".join(check_analysis_settings(p))
        assert "Corps of Engineers #1" in said, said
