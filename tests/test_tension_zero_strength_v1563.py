# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D536 (v0.1.563): the Ordinary Method reads a base in tension on the
Mohr-Coulomb line carried into tension, ``max(0, c*l + N'*tan(phi'))``
with N' negative, as the other eight methods have since v0.1.560-0.1.562.
Until v0.1.562 it alone clipped N' at zero, so a base in tension kept its
whole cohesion.

The invariants
--------------
1. On both paths of the method (the circle and the general moment path of
   a polyline) every base resists ``max(0, c*l + N'*tan(phi'))``, with N'
   the method's own effective normal, ``W cos a - u l cos^2 a`` (Turnbull &
   Hvorslev 1967; USACE EM 1110-2-1902, 2003, Eq. C-12): friction is
   negative where N' < 0, and the bases whose sum is negative resist
   nothing and are listed in ``details["tension_zero_strength"]``.
2. On the circle the factor is the closed sum of that strength over the
   driving moment, C-12 itself with the straight envelope.
3. ``methods.ordinary.SIGNED_EFFECTIVE_NORMAL`` off rebuilds the clip
   (rule 7: the factor drops by more than 1 % with it on); with
   ``base.ZERO_STRENGTH_IN_TENSION`` off the strength may be negative, as
   the reference program allows when its option is off.
4. A slope with no base in tension does not move by a bit.

The references (rule 1)
-----------------------
The closed form of the Ordinary Method (Fellenius 1936; Eq. C-12 above)
written out here from the slices, not read from anything the method
publishes; and Coulomb's (1776) straight envelope, which reaches zero
strength at sigma' = -c / tan(phi'). The reference program's results file
stores exactly this on every Fellenius base with N' < 0 of the 02 bank
(problems 12 and 13): frictional strength negative, cohesive strength
whole, and both zero where their sum is negative (v0.1.560's changelog).

The witness is the artesian crest of ``test_tension_zero_strength_v1561``
(ru = 1.3 over a weak upper layer), where every base of the layer is in
tension and the deeper ones lose all their strength.

Cost: a handful of 30-slice circles, well under a second.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_tension_zero_strength_v1561 import _CIRCLE, _parts, _slope  # noqa: E402

ORD = "ordinary_fellenius"
_CACHE: dict = {}


def _run(ru=1.3, signed=True, floor=True, polyline=False):
    key = (ru, signed, floor, polyline)
    if key in _CACHE:
        return _CACHE[key]
    from ogr_slip2d.methods import base, method_registry, ordinary
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipCircle
    p = _slope(ru)
    cx, cy, r = _CIRCLE
    surf = SlipCircle(centre_x=cx, centre_y=cy, radius=r)
    if polyline:
        surf = _polyline_of(surf)
    saved = (ordinary.SIGNED_EFFECTIVE_NORMAL, base.ZERO_STRENGTH_IN_TENSION)
    ordinary.SIGNED_EFFECTIVE_NORMAL = signed
    base.ZERO_STRENGTH_IN_TENSION = floor
    try:
        sl = slice_surface(p, surf, num_slices=30)
        res = method_registry()[ORD]().compute_fos(p, surf, sl)
    finally:
        ordinary.SIGNED_EFFECTIVE_NORMAL, base.ZERO_STRENGTH_IN_TENSION = saved
    _CACHE[key] = res
    return res


def _polyline_of(circle):
    """``circle`` as a 21-vertex polyline sampled from its own slice
    bases on the dry slope, to reach the general moment path on the same
    mass (the trick of ``test_own_base_stress_v1210``)."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface
    sl = slice_surface(_slope(0.0), circle, num_slices=20)
    pts = [(sl.slices[0].base_x_left, sl.slices[0].base_y_left)]
    pts += [(s.base_x_right, s.base_y_right) for s in sl.slices]
    return SlipSurface(polyline=Polyline([Vertex(x, y) for x, y in pts]))


def _n_eff(res):
    """The method's own effective normal per slice, from what it publishes
    as its total normal (``N' + u l``, no support here)."""
    return [n - s.pore_pressure * s.base_length
            for n, s in zip(res.details["solved_base_normal"], res.slices)]


def _strength(c, tan_phi, n_eff, length, floor=True):
    s = c * length + n_eff * tan_phi
    return max(0.0, s) if floor else s


class TestTheWitness:
    def test_the_crest_has_both_kinds_of_base(self):
        """Some bases keep a strength below c*l (negative friction), some
        lose it all: the two cases the rule tells apart."""
        r = _run()
        parts = _parts(r)
        n = _n_eff(r)
        partial = [i for i, (pp, ne) in enumerate(zip(parts, n))
                   if ne < 0.0 < _strength(pp[0], pp[1], ne, pp[4])]
        gone = [i for i, (pp, ne) in enumerate(zip(parts, n))
                if _strength(pp[0], pp[1], ne, pp[4], floor=False) < 0.0]
        assert partial and gone, (partial, gone)


class TestTheStrengthIsTheStraightEnvelope:
    def test_on_both_paths(self):
        for polyline in (False, True):
            r = _run(polyline=polyline)
            parts = _parts(r)
            want_floored = []
            for i, (pp, ne, got) in enumerate(zip(parts, _n_eff(r),
                                                  r.base_shear_strength)):
                c, tp, _w, _u, length = pp[:5]
                want = _strength(c, tp, ne, length)
                assert abs(got - want) <= 1e-9 * max(1.0, c * length), (
                    polyline, i, got, want)
                if c * length + ne * tp < 0.0:
                    want_floored.append(i)
            assert r.details["tension_floor"] is True
            assert r.details["tension_zero_strength"] == want_floored, (
                polyline, r.details["tension_zero_strength"], want_floored)

    def test_the_factor_is_the_closed_sum(self):
        """C-12 with the straight envelope, written out from the slices."""
        r = _run()
        num = den = 0.0
        for c, tp, w, u, length, _b, a, arm in _parts(r):
            ca = math.cos(a)
            num += _strength(c, tp, w * ca - u * length * ca * ca, length)
            den += w * arm
        want = num / abs(den)
        assert math.isclose(r.fos, want, rel_tol=1e-10), (r.fos, want)


class TestTheSwitches:
    def test_the_signed_normal_moves_it(self):
        """Rule 7: with the clip the crest keeps its cohesion and the
        factor is higher (0.2 % on this circle, whose crest layer is a
        small part of the mass)."""
        on, off = _run(), _run(signed=False)
        assert off.details["tension_zero_strength"] == []
        assert on.fos < off.fos * (1.0 - 1e-3), (on.fos, off.fos)
        parts = _parts(off)
        for pp, ne, got in zip(parts, _n_eff(off), off.base_shear_strength):
            c, tp, _w, _u, length = pp[:5]
            want = c * length + max(0.0, ne) * tp
            assert abs(got - want) <= 1e-9 * max(1.0, c * length)

    def test_without_the_floor_the_strength_may_be_negative(self):
        r = _run(floor=False)
        assert r.details["tension_floor"] is False
        assert r.details["tension_zero_strength"] == []
        assert min(r.base_shear_strength) < 0.0
        assert r.fos < _run().fos


class TestNothingInTension:
    def test_a_dry_slope_does_not_move_by_a_bit(self):
        for polyline in (False, True):
            on = _run(ru=0.0, polyline=polyline)
            off = _run(ru=0.0, signed=False, polyline=polyline)
            assert on.details["tension_zero_strength"] == []
            assert on.fos == off.fos, (polyline, on.fos, off.fos)
            assert on.base_shear_strength == off.base_shear_strength
