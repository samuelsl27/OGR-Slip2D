# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
v0.1.586 (D501) -- Janbu's Generalized Procedure of Slices
(``ogr_slip2d.methods.janbu_generalized``).

WHAT INVARIANT THIS PROTECTS.

1. **The published case (rule 1).** Cheng & Lau (2014), Fig. 2.4 and Table
   2.6: slope (4,0) (5,0) (10,5) (12,5), water table (4,0) (5,0) (10,4)
   (12,4), c' 5 kPa, phi' 36 degrees, the circle from x = 5 to x = 12 with
   R = 12, ten slices; "Janbu rigorous" 1.024 (iterations ending 1.0235).
   The slice table of the book is reproduced exactly -- base angles, base
   lengths, pore pressures -- with the slice boundaries of the book (eight
   of 0.625 m on the face, two of 1 m on the crest) and a unit weight of 18,
   whose weights are those of the table, 19/18 below the text's 19. On it
   the methods OGR already had give the book's values (Spencer 1.0280
   against Morgenstern-Price 1.028; Bishop 1.0255 against 1.023; the Janbu
   correction factor 1.0402, the book's own), so the model is the book's.
   Janbu's generalized procedure gives 1.0285: 1 % of 1.024 is asked. Its
   ratio to Simplified Janbu on the same slices, 1.0285 (the book: 1.0235
   / 0.9971 = 1.0265), to 0.5 %, which leaves out what the two share (the
   last slice, whose base the book gives u = 0.36 kPa and OGR 0).
2. **Moment equilibrium of each slice (the procedure's own claim).** On the
   converged state, the moments of the interslice forces about the middle
   of each base close to 1 % of b·max|E| on the slices away from the crest
   vertex, where eq. 6.83's central differences are crude.
3. **Its first pass is Simplified Janbu** (X = 0): one outer iteration is
   bounded by it, and the procedure starts from it, as the sources say.
4. **Rule 7.** The line of thrust moves the factor; ``build_method`` hands
   the ratio over; the analysis refuses a ratio outside (0, 1); a surface
   that does not settle is failed with its own code.
5. **The damped iteration.** On the bank's G5 002 (a gravity wall, manual
   EM08 of another reference) the plain iteration of the sources diverges,
   and a damped attempt converges; on Cheng & Lau's example the damped and
   the plain iterations reach the same factor.
6. **The stencil of one thrust height** (``THRUST_HEIGHT_STENCIL``): with 80
   slices on a deep circle the neighbours' differences of eq. 6.83 have no
   solution and the span of one h_t has, 0.5 % from Spencer; on the book's
   slices the two are the same.

The EM08 and the 80-slice arc are the dearest cases here, about a second
each.
"""
from __future__ import annotations

import math

GAMMA = 18.0
CUTS = [5 + 0.625 * k for k in range(9)] + [11.0, 12.0]
CHENG_RIGOROUS = 1.024
CHENG_RATIO = 1.0235 / 0.9971


def _model():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project
    ext = Polyline(vertices=[Vertex(0, 0), Vertex(5, 0), Vertex(10, 5),
                             Vertex(16, 5), Vertex(16, -5), Vertex(0, -5)],
                   closed=True)
    ext.ensure_ccw()
    p = Project("Cheng & Lau 2014, Fig. 2.4")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    wt = Boundary(polyline=Polyline(vertices=[
        Vertex(0, 0), Vertex(5, 0), Vertex(10, 4), Vertex(16, 4)],
        closed=False), btype=BoundaryType.WATER_TABLE)
    p.add_boundary(wt)
    p.materials = [Material(
        name="S", unit_weight=GAMMA,
        strength=MohrCoulomb(cohesion=5.0, friction_angle=36.0),
        pore_pressure=PorePressureType.WATER_TABLE, water_surface_id=wt.id)]
    p.settings.methods.tolerance = 1e-5
    return p


def _circle():
    from ogr_slip2d.surface import SlipCircle
    # through (5, 0) and (12, 5) with R = 12, the centre above the slope
    L = math.hypot(7.0, 5.0)
    d = math.sqrt(144.0 - (L / 2) ** 2)
    return SlipCircle(centre_x=8.5 - 5.0 / L * d, centre_y=2.5 + 7.0 / L * d,
                      radius=12.0)


_SHARED: dict = {}


def _solved():
    if not _SHARED:
        from ogr_slip2d.analysis_runner import build_method
        from ogr_slip2d.slicer import slice_surface
        p, c = _model(), _circle()
        sl = slice_surface(p, c, cuts=CUTS)
        _SHARED.update(p=p, c=c, sl=sl)
        for mid in ("janbu_generalized", "janbu_simplified", "spencer"):
            _SHARED[mid] = build_method(p, mid, 10).compute_fos(p, c, sl)
    return _SHARED


class TestTheBooksExample:

    def test_the_slices_are_the_books(self):
        sl = _solved()["sl"].slices
        table = [(2.50, 16.09, 0.650, 1.57), (7.29, 19.22, 0.662, 4.52),
                 (11.65, 22.41, 0.676, 7.09), (15.54, 25.69, 0.694, 9.26),
                 (18.93, 29.05, 0.715, 10.99), (21.76, 32.52, 0.741, 12.23),
                 (23.99, 36.14, 0.774, 12.94), (25.51, 39.94, 0.815, 13.04),
                 (32.64, 45.28, 1.421, 7.98)]
        for s, (w, a, l, u) in zip(sl, table):
            assert abs(s.weight - w) <= 0.01, (s.weight, w)
            assert abs(math.degrees(s.base_angle) - a) <= 0.01
            assert abs(s.base_length - l) <= 0.001
            assert abs(s.pore_pressure - u) <= 0.01

    def test_janbu_rigorous(self):
        r = _solved()["janbu_generalized"]
        assert r.is_valid, r.error_message
        assert abs(r.fos - CHENG_RIGOROUS) <= 0.01 * CHENG_RIGOROUS, r.fos

    def test_its_ratio_to_simplified_janbu(self):
        s = _solved()
        ratio = s["janbu_generalized"].fos / s["janbu_simplified"].fos
        assert abs(ratio - CHENG_RATIO) <= 0.005 * CHENG_RATIO, ratio

    def test_it_lands_where_the_complete_methods_do(self):
        s = _solved()
        assert abs(s["janbu_generalized"].fos - s["spencer"].fos) \
            <= 0.005 * s["spencer"].fos


class TestTheMomentsOfEachSlice:

    def test_the_interslice_moments_close(self):
        from ogr_slip2d.methods.janbu_generalized import JanbuGeneralized
        s = _solved()
        p, c, sl = s["p"], s["c"], s["sl"]
        slist = list(sl)
        m = JanbuGeneralized(tolerance=1e-8)
        super(JanbuGeneralized, m).compute_fos(p, c, sl)
        X = [0.0] * (len(slist) + 1)
        for _ in range(40):
            E = m._horizontal_forces(slist)
            X = m._interslice_shear(slist, E)
            m._upward = [X[i] - X[i + 1] for i in range(len(slist))]
            super(JanbuGeneralized, m).compute_fos(p, c, sl)
        E = m._horizontal_forces(slist)
        b = m._boundaries(slist)
        r = m.thrust_ratio
        e_max = max(map(abs, E))
        for i, sc in enumerate(slist[:7]):      # away from the vertex
            w = sc.base_x_right - sc.base_x_left
            moment = (-(w / 2) * (X[i] + X[i + 1])
                      + (w / 2) * math.tan(sc.base_angle) * (E[i] + E[i + 1])
                      - r * b[i][2] * E[i] + r * b[i + 1][2] * E[i + 1])
            assert abs(moment) <= 0.01 * w * e_max, (i, moment)


class TestTheSettingMovesTheNumber:

    def test_the_line_of_thrust(self):
        from ogr_slip2d.methods.janbu_generalized import JanbuGeneralized
        s = _solved()
        low = JanbuGeneralized(tolerance=1e-5, thrust_ratio=0.2) \
            .compute_fos(s["p"], s["c"], s["sl"]).fos
        high = JanbuGeneralized(tolerance=1e-5, thrust_ratio=0.5) \
            .compute_fos(s["p"], s["c"], s["sl"]).fos
        assert low != high and abs(low - high) > 1e-4, (low, high)

    def test_build_method_hands_it_over(self):
        from ogr_slip2d.analysis_runner import build_method
        p = _model()
        p.settings.advanced.janbu_gps_thrust_ratio = 0.4
        m = build_method(p, "janbu_generalized", 10)
        inner = getattr(m, "inner", m)
        assert getattr(inner, "thrust_ratio", getattr(m, "thrust_ratio",
                                                       None)) == 0.4

    def test_the_analysis_refuses_a_ratio_outside(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        p = _model()
        p.settings.advanced.janbu_gps_thrust_ratio = 1.0
        assert "line of thrust" in " ".join(check_analysis_settings(p))

    def test_a_surface_that_does_not_settle_is_failed(self):
        from ogr_slip2d.interpretation import error_code
        from ogr_slip2d.methods.base import REASON_THRUST_LINE_NOT_CONVERGED
        from ogr_slip2d.methods.janbu_generalized import (
            JanbuGeneralized, MIN_OUTER_ITERATIONS)
        from ogr_slip2d.methods import janbu_generalized as jg
        s = _solved()
        old = jg.MIN_OUTER_ITERATIONS
        jg.MIN_OUTER_ITERATIONS = 1
        try:
            r = JanbuGeneralized(tolerance=1e-12, max_iterations=1) \
                .compute_fos(s["p"], s["c"], s["sl"])
        finally:
            jg.MIN_OUTER_ITERATIONS = old
        assert MIN_OUTER_ITERATIONS == old
        assert not r.is_valid and r.fos is not None
        assert r.reason == REASON_THRUST_LINE_NOT_CONVERGED
        assert error_code(r) == -111


# ----------------------------------------------------------------------
#: Engineering manual 8 (EM08, 03/2016) of another reference, a slope with a
#: gravity wall, no water (the bank's G5 002): the interfaces of its table on p. 3, the wall a
#: rigid body (Infinite Strength, gamma 23), a strip of 10 kPa on 26.00 to
#: 34.30, the bottom at -18.07 (not published). The circle is the critical
#: one of OGR's Bishop search of the bank (Bishop 1.859315, as there).
EM08_GROUND = [(0.00, -4.75), (10.81, -3.64), (16.80, -4.54), (18.59, 0.63),
               (19.62, 0.71), (19.71, 0.71), (26.00, 2.80), (34.30, 3.20),
               (40.00, 4.12)]
EM08_CONTACTS = (
    [(16.80, -4.54), (18.87, -4.57), (19.17, -2.48), (19.62, 0.71)],
    [(19.17, -2.48), (27.61, -1.75), (32.66, -0.74), (40.00, 0.36)],
    [(0.00, -8.07), (19.06, -7.50), (31.40, -5.77), (40.00, -5.05)],
)
EM08_CIRCLE = (17.0, 6.0, 10.791126)


def _em08():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.loads import DistributedLoad, LoadDistribution
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.materials.builtin_models import InfiniteStrength
    from ogr_core.project import Project
    p = Project("EM08")
    ext = Polyline(vertices=[Vertex(0, -18.07), Vertex(40, -18.07)]
                   + [Vertex(*v) for v in reversed(EM08_GROUND)], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    for c in EM08_CONTACTS:
        p.add_boundary(Boundary(polyline=Polyline(
            vertices=[Vertex(*v) for v in c], closed=False),
            btype=BoundaryType.MATERIAL))
    wall = Material(name="Wall", unit_weight=23.0,
                    strength=InfiniteStrength())
    sf = Material(name="S-F", unit_weight=17.5,
                  strength=MohrCoulomb(cohesion=0.0, friction_angle=31.5))
    mg = Material(name="MG", unit_weight=19.0,
                  strength=MohrCoulomb(cohesion=8.0, friction_angle=29.0))
    ms = Material(name="MS", unit_weight=18.0,
                  strength=MohrCoulomb(cohesion=16.0, friction_angle=26.5))
    p.materials = [ms, wall, sf, mg]
    p.resolve_regions()
    for m, (x, y) in ((wall, (18.6, -2.0)), (sf, (30.0, 1.0)),
                      (mg, (20.0, -12.0)), (ms, (25.0, -3.5))):
        p.assign_material_at(x, y, m.id)
    p.add_distributed_load(DistributedLoad(
        start=Vertex(26.0, 2.8), end=Vertex(34.3, 3.2), magnitude_1=10.0,
        distribution=LoadDistribution.CONSTANT, name="q"))
    p.settings.methods.tolerance = 1e-4
    return p


def _em08_gps(relaxations=None):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.methods import janbu_generalized as jg
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    old = jg.RELAXATIONS
    if relaxations is not None:
        jg.RELAXATIONS = relaxations
    try:
        p = _em08()
        return GridSearch(method=build_method(p, "janbu_generalized", 50),
                          num_slices=50, min_area=0.0).evaluate_circle(
            p, SlipCircle(centre_x=EM08_CIRCLE[0], centre_y=EM08_CIRCLE[1],
                          radius=EM08_CIRCLE[2]))
    finally:
        jg.RELAXATIONS = old


class TestTheDampedIteration:
    """Where the plain iteration of the sources diverges, a damped one
    converges to the procedure's own fixed point (``RELAXATIONS``)."""

    def test_the_plain_iteration_diverges_on_the_wall(self):
        from ogr_slip2d.methods.base import REASON_THRUST_LINE_NOT_CONVERGED
        r = _em08_gps((1.0,))
        assert not r.is_valid
        assert r.reason == REASON_THRUST_LINE_NOT_CONVERGED

    def test_a_damped_attempt_converges(self):
        r = _em08_gps()
        assert r.is_valid, r.error_message
        assert r.details["relaxation"] < 1.0
        # between the complete-equilibrium Spencer (1.8338) and Bishop
        # (1.8593) on this circle: 1.8445
        assert 1.83 < r.fos < 1.86, r.fos

    def test_damping_does_not_move_the_fixed_point(self):
        from ogr_slip2d.methods import janbu_generalized as jg
        s = _solved()
        got = []
        for relaxations in ((1.0,), (0.3,)):
            old = jg.RELAXATIONS
            jg.RELAXATIONS = relaxations
            try:
                got.append(jg.JanbuGeneralized(tolerance=1e-7).compute_fos(
                    s["p"], s["c"], s["sl"]).fos)
            finally:
                jg.RELAXATIONS = old
        assert abs(got[0] - got[1]) <= 1e-5, got


class TestTheStencilOfTheThrustHeight:
    """``THRUST_HEIGHT_STENCIL``: on slices much narrower than the line of
    thrust is high, eq. 6.83's neighbours' difference has no converging
    iteration; the span of one h_t has, near Spencer, whatever the slicing.
    The model is the deep circle of an undrained embankment of
    ``test_moment_axis_v1126``, with 80 slices."""

    def _arc(self, on):
        import sys
        from pathlib import Path
        sys.path.insert(0, str(Path(__file__).parent))
        import test_moment_axis_v1126 as T
        from ogr_slip2d.methods import janbu_generalized as jg
        from ogr_slip2d.methods import method_registry
        p = T._two_layer_slope(num_slices=80)
        p.settings.search.axis_x, p.settings.search.axis_y = T._DEEP[:2]
        circle, spencer = T._resolved_circle(
            p, method_registry()["spencer"](), T._DEEP, 80)
        old = jg.THRUST_HEIGHT_STENCIL
        jg.THRUST_HEIGHT_STENCIL = on
        try:
            gps = jg.JanbuGeneralized(tolerance=1e-4).compute_fos(
                p, circle, spencer.slices)
        finally:
            jg.THRUST_HEIGHT_STENCIL = old
        return gps, spencer

    def test_with_it_the_procedure_converges_near_spencer(self):
        gps, spencer = self._arc(True)
        assert gps.is_valid, gps.error_message
        assert abs(gps.fos - spencer.fos) <= 0.005 * spencer.fos, (
            gps.fos, spencer.fos)

    def test_without_it_there_is_no_solution(self):
        gps, _ = self._arc(False)
        assert not gps.is_valid

    def test_on_the_books_slices_it_is_eq_6_83(self):
        from ogr_slip2d.methods import janbu_generalized as jg
        s = _solved()
        old = jg.THRUST_HEIGHT_STENCIL
        jg.THRUST_HEIGHT_STENCIL = False
        try:
            plain = jg.JanbuGeneralized(tolerance=1e-5).compute_fos(
                s["p"], s["c"], s["sl"]).fos
        finally:
            jg.THRUST_HEIGHT_STENCIL = old
        assert abs(plain - s["janbu_generalized"].fos) <= 1e-5
