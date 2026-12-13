# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D536 (v0.1.561): a slice base in tension resists with ``max(0, c + sigma'
tan phi)``, never with a negative strength. Here for the methods with no
inter-slice shear: Bishop Simplified and both Janbu (the prescribed-
inclination family is v0.1.560's). The Ordinary Method needs nothing: it
reads the strength at the effective normal clipped at zero (D198,
v0.1.216), c l + max(0, N') tan phi, which is never negative.

The invariants
--------------
1. Bishop: each slice's term ``[c b + (W - u b) tan phi] / m_alpha``, which
   is its base strength ``c l + (N - u l) tan phi``, enters the sum as
   ``max(0, ...)``; the slices it floors are published, with a strength of
   0 and the normal of the vertical equilibrium with no shear, W / cos a.
2. Nothing moves on a surface with no base in tension, bit for bit.

The references (rule 1)
-----------------------
Identity: Bishop's closed sum (Bishop 1955) recomputed here from the
published slices, with the floor. The case that needs the floor is a
slope whose crest layer is artesian, ru = 1.3, over a soil with no pore
pressure: N' = W cos a (1 - ru) is negative on every base of the layer, and
the circle (24; 24) R 25 crosses it at the crest, where c l + N' tan phi
is negative on three slices.
The reference program's results for the 30 bases of its verification
manual where c + sigma' tan phi < 0 (all methods) store both parts of the
strength as zero; v0.1.560's changelog has the census.

Cost: a handful of 30-slice circles, well under a second.
"""
from __future__ import annotations

import math

_CIRCLE = (24.0, 24.0, 25.0)


def _slope(ru):
    """A 2:1 slope 10 high, toe (10, 0), crest (30, 10). Below y = 6 a
    soil with c = 10, phi = 30 and no pore pressure; above it a layer with
    c = 1, phi = 30 and ``ru`` (artesian at 1.3), where every base is in
    tension and the deeper ones lose all their strength."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    p = Project("artesian crest")
    ext = Polyline(vertices=[Vertex(x, y) for x, y in (
        (-10, -10), (60, -10), (60, 10), (30, 10), (10, 0), (-10, 0))],
        closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(
        vertices=[Vertex(22, 6), Vertex(60, 6)], closed=False),
        btype=BoundaryType.MATERIAL))
    low = Material(name="low", unit_weight=20.0,
                   strength=MohrCoulomb(cohesion=10.0, friction_angle=30.0))
    high = Material(
        name="high", unit_weight=20.0,
        strength=MohrCoulomb(cohesion=1.0, friction_angle=30.0),
        pore_pressure=(PorePressureType.RU_COEFFICIENT if ru
                       else PorePressureType.NONE),
        ru=ru)
    p.materials = [low, high]
    p.assign_material_at(40.0, 0.0, low.id)
    p.assign_material_at(40.0, 8.0, high.id)
    p.settings.methods.num_slices = 30
    return p


def _run(method_id, ru=1.3, on=True, tolerance=1e-10):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.methods import base
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    p = _slope(ru)
    p.settings.methods.tolerance = tolerance
    saved = base.ZERO_STRENGTH_IN_TENSION
    base.ZERO_STRENGTH_IN_TENSION = on
    try:
        m = build_method(p, method_id, 30)
        cx, cy, r = _CIRCLE
        return GridSearch(method=m, num_slices=30, min_area=0.0
                          ).evaluate_circle(p, SlipCircle(
                              centre_x=cx, centre_y=cy, radius=r))
    finally:
        base.ZERO_STRENGTH_IN_TENSION = saved


_CACHE: dict = {}


def _res(method_id, **kw):
    key = (method_id, tuple(sorted(kw.items())))
    if key not in _CACHE:
        _CACHE[key] = _run(method_id, **kw)
    return _CACHE[key]


def _parts(r):
    """``(c, tan phi, W, u, l, b, alpha, arm)`` of every slice of ``r``."""
    from ogr_slip2d.external_forces import slice_forces
    from ogr_slip2d.methods.bishop import BishopSimplified
    out = []
    for s in r.slices:
        c, tp = BishopSimplified._local_c_phi(s, s.material, 0.0)
        out.append((c, tp, slice_forces(s, 0.0, 0.0).w_total,
                    s.pore_pressure, s.base_length, s.width, s.base_angle,
                    s.weight_arm_ratio))
    return out


class TestBishop:
    def test_the_floor_bites_on_this_slope(self):
        r = _res("bishop_simplified")
        assert r.converged and r.fos > 0
        assert r.details["tension_floor"] is True
        floored = r.details["tension_zero_strength"]
        assert 0 < len(floored) < len(list(r.slices)), floored

    def test_the_factor_is_the_floored_sum(self):
        """Invariant 1, against Bishop's sum recomputed here."""
        r = _res("bishop_simplified")
        s = r.details["slide_sign"]
        parts = _parts(r)
        drive = sum(s * w * arm for _c, _t, w, _u, _l, _b, _a, arm in parts)
        F = 1.0
        for _ in range(500):
            res = 0.0
            for c, tp, w, u, _l, b, a, _arm in parts:
                m_alpha = math.cos(a) + s * math.sin(a) * tp / F
                res += max(0.0, (c * b + (w - u * b) * tp) / m_alpha)
            F_new = res / drive
            if abs(F_new - F) < 1e-13:
                break
            F = F_new
        assert math.isclose(r.fos, F_new, rel_tol=1e-8), (r.fos, F_new)

    def test_the_floored_slices_publish_what_was_solved(self):
        r = _res("bishop_simplified")
        for i in r.details["tension_zero_strength"]:
            s = list(r.slices)[i]
            assert r.base_shear_strength[i] == 0.0
            assert math.isclose(r.base_normal_force[i],
                                s.weight / math.cos(s.base_angle),
                                rel_tol=1e-9)

    def test_the_switch_moves_it(self):
        """Rule 7."""
        on = _res("bishop_simplified")
        off = _res("bishop_simplified", on=False)
        assert off.details["tension_zero_strength"] == []
        assert on.fos > off.fos * 1.005, (on.fos, off.fos)


class TestJanbu:
    def test_both_floor_and_publish(self):
        for mid in ("janbu_simplified", "janbu_corrected"):
            on = _res(mid)
            off = _res(mid, on=False)
            floored = on.details["tension_zero_strength"]
            assert floored, mid
            for i in floored:
                assert on.base_shear_strength[i] == 0.0
            assert on.fos > off.fos, (mid, on.fos, off.fos)


class TestNothingInTension:
    def test_a_dry_slope_does_not_move_by_a_bit(self):
        for mid in ("bishop_simplified", "janbu_simplified",
                    "janbu_corrected"):
            on = _run(mid, ru=0.0, on=True, tolerance=1e-4)
            off = _run(mid, ru=0.0, on=False, tolerance=1e-4)
            assert on.details["tension_zero_strength"] == [], mid
            assert on.fos == off.fos, (mid, on.fos, off.fos)
