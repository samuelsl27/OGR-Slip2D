# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D497 (v0.1.556): a tie in the apportionment of the slices is broken by the
geometry, never by rounding, so the factor of a circle is continuous in the
position of its centre.

The invariant
-------------
``_share_out`` spends the slices on the segments between mandatory cuts by
largest remainder. A circle meets two horizontal lines (a level ground and a
level contact, or two level contacts) at points symmetric about its centre, so
the two end segments between them are EQUALLY wide whatever the circle, and
their remainders tie. Until v0.1.555 the spare slice went to whichever of the
two the last bits made larger. On bank problem 023 (whose geometry this model
copies: toe y = 8, contacts y = 8 under the slope and y = 4) the circle
(17.833333333333332; 8.066666666666666) R 8.0483 gave Ordinary 1.243467 and
x + 4e-15 gave 1.291115, as did every x within 1e-3, and the grid search
published the one-x value as its minimum.

The references (rule 1)
-----------------------
Two identities, no measured number:

* continuity: the same circle with its centre moved by 4e-15, 1e-9 and 1e-5
  has the same slices and a factor within 1e-5 of the unmoved one;
* reflection: the model and the circle reflected about x = 0 are the same
  problem, so they have the same slice widths (in reverse order) and the same
  factor (as D222 measured for this family, to 1e-10). It held before the
  change too; it is here so that a tie rule reading something that a
  reflection changes is caught.

The continuity test fails with ``slicer.SHARE_OUT_TIES`` off (Ordinary
1.103026 at x + 4e-15 against 1.062320 at x on this model), and so does the
rule's own test (the spare slice goes to the toe segment).
"""
from __future__ import annotations

_X0 = 17.833333333333332
_CY = 8.066666666666666
_R = 8.0483
_SHIFTS = (0.0, 4e-15, -4e-15, 1e-9, -1e-9, 1e-5, -1e-5)


def _model(sign=1.0):
    """Problem 023's geometry, reflected about x = 0 when ``sign`` is -1."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    def line(pts, closed=False):
        vs = [Vertex(sign * x, y) for x, y in pts]
        if sign < 0:
            vs.reverse()
        pl = Polyline(vertices=vs, closed=closed)
        if closed:
            pl.ensure_ccw()
        return pl

    p = Project("d497")
    p.add_boundary(Boundary(polyline=line(
        [(0, 0), (40, 0), (40, 4), (40, 8), (40, 16), (26, 16), (10, 8),
         (0, 8), (0, 4)], closed=True), btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=line([(40, 8), (10, 8)]),
                            btype=BoundaryType.MATERIAL))
    p.add_boundary(Boundary(polyline=line([(40, 4), (0, 4)]),
                            btype=BoundaryType.MATERIAL))
    upper = Material(name="Upper", unit_weight=20,
                     strength=MohrCoulomb(cohesion=95, friction_angle=15))
    middle = Material(name="Middle", unit_weight=20,
                      strength=MohrCoulomb(cohesion=15, friction_angle=0))
    lower = Material(name="Lower", unit_weight=20,
                     strength=MohrCoulomb(cohesion=20, friction_angle=0))
    p.materials = [upper, middle, lower]
    p.assign_material_at(sign * 30.0, 12.0, upper.id)
    p.assign_material_at(sign * 20.0, 6.0, middle.id)
    p.assign_material_at(sign * 20.0, 2.0, lower.id)
    p.settings.methods.num_slices = 25
    return p


def _evaluate(p, cx, method="ordinary_fellenius"):
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    g = GridSearch(method=method_registry()[method](), num_slices=25,
                   min_area=0.0)
    return g.evaluate_circle(p, SlipCircle(centre_x=cx, centre_y=_CY,
                                           radius=_R))


def _widths(res):
    return [s.width for s in res.slices.slices]


class TestTheTieIsGeometric:

    def test_the_two_end_segments_do_tie(self):
        # The premise: the circle crosses y = 8 (the toe on the left, the
        # contact on the right) and y = 4 at x symmetric about its centre, and
        # those are cuts, so the two end segments are equally wide. Without it
        # the tests below prove nothing.
        import math
        res = _evaluate(_model(), _X0 + 1e-5)
        assert res is not None and res.fos is not None
        cx = _X0 + 1e-5
        h8 = math.sqrt(_R ** 2 - (_CY - 8.0) ** 2)
        h4 = math.sqrt(_R ** 2 - (_CY - 4.0) ** 2)
        bounds = [s.base_x_left for s in res.slices.slices]
        bounds.append(res.slices.slices[-1].base_x_right)
        for x in (cx - h8, cx - h4, cx + h4, cx + h8):
            assert min(abs(b - x) for b in bounds) < 1e-6, (x, bounds)

    def test_the_factor_is_continuous_in_the_centre(self):
        p = _model()
        for method in ("ordinary_fellenius", "bishop_simplified"):
            ref = _evaluate(p, _X0, method)
            for dx in _SHIFTS:
                res = _evaluate(p, _X0 + dx, method)
                assert res is not None and res.fos is not None, (method, dx)
                assert abs(res.fos - ref.fos) < 1e-5 * ref.fos, (
                    method, dx, res.fos, ref.fos)
                assert len(res.slices.slices) == len(ref.slices.slices)
                for w, w0 in zip(_widths(res), _widths(ref)):
                    assert abs(w - w0) < 1e-6, (method, dx, w, w0)

    def test_the_reflection_is_the_same_problem(self):
        p, q = _model(), _model(-1.0)
        for dx in (0.0, 4e-15, 1e-5):
            a = _evaluate(p, _X0 + dx)
            b = _evaluate(q, -(_X0 + dx))
            assert a is not None and b is not None, dx
            assert abs(a.fos - b.fos) < 1e-8 * a.fos, (dx, a.fos, b.fos)
            for w, v in zip(_widths(a), reversed(_widths(b))):
                assert abs(w - v) < 1e-9, (dx, w, v)

    def test_the_spare_slice_goes_to_the_deeper_segment(self):
        # The rule itself: of the two tied end segments, the one under the
        # slope holds about three times the soil of the one under the toe.
        res = _evaluate(_model(), _X0 + 1e-5)
        w = _widths(res)
        assert w[0] > 1.5 * w[1], w[:3]          # toe segment: one slice
        assert abs(w[-2] - w[-3]) < 1e-9, w[-4:]  # under the slope: two


class TestTheApportionment:

    def test_a_tie_follows_the_key_and_a_difference_does_not(self):
        from ogr_slip2d import slicer
        segs = [(0.0, 1.0), (1.0, 3.0), (3.0, 4.0)]
        key = {(0.0, 1.0): 1.0, (3.0, 4.0): 5.0, (1.0, 3.0): 0.0}.get
        # Equal remainders: the key decides, whatever the order.
        assert slicer._apportion_pick([0.5, 0.1, 0.5], segs, key) == 2
        assert slicer._apportion_pick([0.5, 0.1, 0.5 + 1e-14], segs,
                                      key) == 2
        assert slicer._apportion_pick([0.5 + 1e-14, 0.1, 0.5], segs,
                                      key) == 2
        # A real difference is not a tie.
        assert slicer._apportion_pick([0.6, 0.1, 0.5], segs, key) == 0
        # No key: the first of the tied, as ``max`` always did.
        assert slicer._apportion_pick([0.5, 0.1, 0.5 + 1e-14], segs) == 0

    def test_the_switch_restores_the_old_apportionment(self):
        # Rule 7: off, the rounding decides again and the factor jumps.
        from ogr_slip2d import slicer
        p = _model()
        old = slicer.SHARE_OUT_TIES
        try:
            seen = set()
            for sw in (True, False):
                slicer.SHARE_OUT_TIES = sw
                vals = {round(_evaluate(p, _X0 + dx).fos, 4)
                        for dx in _SHIFTS}
                seen.add((sw, len(vals)))
        finally:
            slicer.SHARE_OUT_TIES = old
        assert (True, 1) in seen, seen
        assert (False, 1) not in seen, seen
