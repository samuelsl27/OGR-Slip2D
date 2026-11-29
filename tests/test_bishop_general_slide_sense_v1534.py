# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.534 (D168) — on a surface that is not a circle, Bishop's sense of
sliding is the sense the moment balance turns in, not the sign of
``sum W sin a``.

THE INVARIANT. Bishop's base shear appears twice in the general branch,
and it is ONE force:

* in each slice's vertical equilibrium, which gives the base normal and
  m_alpha: ``N cos a + (S/F) sin a = W``, with ``a = slide_sign * base_angle``;
* in the moment balance about the axis (Fredlund and Krahn 1977, the
  general form with a moment axis), where ``moment_balance.moment_geometry``
  signs it ``shear_sign`` per slice from the rotation of the block about the
  axis.

Both have to push the same way. Until v0.1.533, ``slide_sign`` came from
``sum W(1 + kv) sin a``, which is the CIRCLE's reading of the sense: on a
circle ``sin a = (x - xc)/R``, so that sum is exactly minus the weight's
moment about the centre over R, and the two readings cannot disagree. On a
polyline they can. On the phi = 0 polyline of the bank's D168 (a 36 m scarp
at an inclination beta, ends fixed at (20, 30) and (100, 10)), the sum
changes sign between 76.445 and 76.45 deg (from -11.5 to +0.9 at 76.40 /
76.45) while the block still turns the same way. From there on the shear
of every one of the 30 slices pushed one way in the vertical equilibrium
and the other in the moment balance, the equation had no positive root,
and the iteration crawled to the spurious fixed point F = 0, where the
normals go as 1/F. It stopped at 0.0023 at 78 deg, "converged" and
admitted by the m-alpha check, because the absolute step of 1e-3 (D169)
had become a 43 % step.

THE ANCHORS ARE IDENTITIES, NOT SNAPSHOTS.

* the same-force identity above, slice by slice, on both sides of the
  change of sign of ``sum W sin a``;
* on a circle the two readings of the sense agree (geometry), so the rule
  is the circle's own and the circular branch is not touched by it;
* continuity: nothing physical happens between 76.445 and 76.45 deg, so
  the factor of safety may not jump. It moved from 0.8203 to 0.0044; with
  the sense of the rotation it moves by 2.6e-4 relative;
* rule 7: with ``GENERAL_SENSE_FROM_ROTATION`` off the 0.002303 returns.

Every case evaluates one or two surfaces of 30 slices: well under a second.
"""
from __future__ import annotations

import math

#: Where ``sum W sin a`` changes sign on the scarp polyline, measured with
#: OGR 0.1.533 (`_auditoria/D168_normal/barrido_0.1.533.json` in the
#: bank's manual 02): -1 up to 76.445 deg, +1 from 76.45.
BEFORE_FLIP = 76.445
AFTER_FLIP = 76.45


def _slope():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    ext = Polyline(vertices=[Vertex(0, -20), Vertex(120, -20),
                             Vertex(120, 10), Vertex(70, 10), Vertex(40, 30),
                             Vertex(0, 30)], closed=True)
    ext.ensure_ccw()
    p = Project("phi zero")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Clay", unit_weight=18.0,
                            strength=MohrCoulomb(cohesion=30.0,
                                                 friction_angle=0.0))]
    return p


def _scarp(beta):
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface

    x1 = 20.0 + 36.0 / math.tan(math.radians(beta))
    pts = [(20.0, 30.0), (x1, -6.0), (x1 + 15.0, -8.0), (100.0, 10.0)]
    return SlipSurface(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in pts], closed=False))


_P = _slope()


def _evaluate(beta, **kw):
    """Bishop on the scarp, and the moment geometry the solver built."""
    from ogr_slip2d import moment_balance as mb
    from ogr_slip2d.methods.bishop import BishopSimplified
    from ogr_slip2d.search import BlockSearch

    seen = {}
    orig = mb.moment_geometry

    def spy(*a, **k):
        g = orig(*a, **k)
        seen["g"] = g
        return g

    mb.moment_geometry = spy
    try:
        res = BlockSearch(method=BishopSimplified(**kw),
                          num_slices=30).evaluate_surface(_P, _scarp(beta))
    finally:
        mb.moment_geometry = orig
    return res, seen.get("g")


def _sum_w_sin(res):
    return sum(s.weight * math.sin(s.base_angle) for s in res.slices)


class _Switch:
    """``GENERAL_SENSE_FROM_ROTATION`` set for a block, restored after it
    whatever happens (the runner does not call ``teardown_method``)."""

    def __init__(self, value):
        self.value = value

    def __enter__(self):
        from ogr_slip2d.methods import bishop
        self.old = bishop.GENERAL_SENSE_FROM_ROTATION
        bishop.GENERAL_SENSE_FROM_ROTATION = self.value

    def __exit__(self, *exc):
        from ogr_slip2d.methods import bishop
        bishop.GENERAL_SENSE_FROM_ROTATION = self.old
        return False


# ======================================================================
class TestTheShearIsOneForce:

    def test_the_witness_straddles_the_change_of_sign(self):
        """The case is SEEN: without this the other tests could pass on a
        geometry where the two readings never disagree."""
        before, _g = _evaluate(BEFORE_FLIP)
        after, _g = _evaluate(AFTER_FLIP)
        assert _sum_w_sin(before) < 0.0 < _sum_w_sin(after)

    def test_same_sense_in_both_equations_on_every_slice(self):
        """FAILS on v0.1.533 at 76.45 and 78 deg: 30 slices of 30 have the
        shear pushing one way in the vertical equilibrium and the other in
        the moment balance."""
        for beta in (60.0, BEFORE_FLIP, AFTER_FLIP, 78.0):
            res, g = _evaluate(beta)
            assert res.fos is not None and g is not None, beta
            sense = res.details["slide_sign"]
            wrong = [i for i, f in enumerate(g.frames)
                     if abs(f[3]) > 1e-9 and f[6] != sense]
            assert not wrong, (beta, sense, wrong)

    def test_on_a_circle_the_two_readings_agree(self):
        """Geometry: ``sin a = (x - xc)/R`` makes ``sum W sin a`` minus the
        weight's moment about the centre over R. So the rule this version
        uses on polylines is the one the circle already had."""
        from ogr_slip2d.external_forces import slice_forces
        from ogr_slip2d.methods.bishop import slide_sense
        from ogr_slip2d.moment_balance import rotation_sense
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipCircle

        for xc, yc, r in ((60.0, 60.0, 62.0), (45.0, 55.0, 50.0)):
            circle = SlipCircle(centre_x=xc, centre_y=yc, radius=r)
            slices = slice_surface(_P, circle, 30)
            s_list = slices.slices if hasattr(slices, "slices") else slices
            assert s_list, (xc, yc, r)
            w = [slice_forces(s, 0.0, 0.0).w_total for s in s_list]
            assert (slide_sense(s_list, 0.0)
                    == -rotation_sense((xc, yc), s_list, w)), (xc, yc, r)


# ======================================================================
class TestTheFactorIsAFactor:

    def test_no_jump_across_the_change_of_sign(self):
        """FAILS on v0.1.533: 0.8203 then 0.0044."""
        before, _g = _evaluate(BEFORE_FLIP)
        after, _g = _evaluate(AFTER_FLIP)
        assert before.converged and after.converged
        rel = abs(after.fos / before.fos - 1.0)
        assert rel < 1e-3, (before.fos, after.fos)

    def test_seventy_eight_degrees_is_not_the_zero_attractor(self):
        """The closure criterion of D168: no converged, admitted factor
        below 0.1 at 78 deg. FAILS on v0.1.533 (0.002303)."""
        from ogr_slip2d.checks import m_alpha_check

        res, _g = _evaluate(78.0)
        assert res.converged and res.fos is not None
        ok = m_alpha_check(res)[0]
        assert not (ok and res.fos < 0.1), res.fos
        assert res.fos > 0.5, res.fos

    def test_the_factor_is_a_fixed_point_of_its_own_pass(self):
        """Tightening the tolerance moves a real root by at most the
        tolerance; it walked the old answer from 0.0023 down to 2.7e-8."""
        loose, _g = _evaluate(78.0)
        tight, _g = _evaluate(78.0, tolerance=1e-8, max_iterations=500)
        assert tight.converged
        assert abs(loose.fos - tight.fos) < 1e-3, (loose.fos, tight.fos)


# ======================================================================
class TestTheSwitch:

    def test_off_brings_back_the_collapse(self):
        """Rule 7: the switch moves the number."""
        with _Switch(False):
            res, _g = _evaluate(78.0)
        assert res.converged
        assert abs(res.fos - 0.002303) < 5e-6, res.fos

    def test_where_the_readings_agree_nothing_moves(self):
        """Bit for bit, on and off, at 60 deg and just before the flip."""
        for beta in (60.0, BEFORE_FLIP):
            on, _g = _evaluate(beta)
            with _Switch(False):
                off, _g = _evaluate(beta)
            assert on.fos == off.fos, (beta, on.fos, off.fos)
            assert on.iterations == off.iterations, beta
