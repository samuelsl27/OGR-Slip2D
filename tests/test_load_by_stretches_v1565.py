# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D538 (v0.1.565): the vertical pressure of a distributed load enters each
vertical slice integrated over the slice's top, not sampled at its
mid-abscissa.

The invariants
--------------
1. Every slice carries, from each load, exactly the integral of that load's
   vertical pressure over the part of its top the load covers: for a
   linear (trapezoidal) pressure, the trapezium between the two abscissae,
   written out here from the load's definition. A load that ends inside a
   slice is carried in part, not whole or not at all.
2. So the whole mass carries the integral of every load over its extent,
   whatever the number of slices: the same total force with 7, 13, 25 and
   31 slices. The midpoint rule of v0.1.564 and before gave a different
   total for each count.
3. ``slicer.LOAD_BY_STRETCHES`` off rebuilds the midpoint rule (rule 7: the
   total moves), and a load that covers every slice whole moves nothing.
4. **The excess pore pressure of a load is B̄ times that same integral over
   the slice's width** (Δu = B̄·Δσv, Skempton 1954), under the ends of the
   load too, in the three places that ask for it: the slicer, the weaker
   material of a base on a contact (D447) and the slices a design standard
   factors (D226c). Since v0.1.634 the core computes it from the two edges
   the slicer passes it, and a call that forgot them would read the load at
   the slice's middle and fail nothing else.

The references (rule 1)
-----------------------
The integral of a linear pressure (the trapezium rule is exact for it), and
the consistency with what the program already did elsewhere: Sarma's
wedges have integrated the same pressure by stretches since v0.1.463, and
the horizontal half of these loads is integrated over the overlap
(``slicer.distributed_loads_on``). Externally, on the reference's own
non-circular surface of verification problem 9 (25 slices, the first one
half under a 20 kPa strip), Janbu corrected, Spencer and GLE come to
+0.000 / -0.054 / +0.006 % of the reference program's results file with
this rule, against -0.64 / -2.45 / -0.50 % with the midpoint (changelog).

Cost: a few slicings of one circle, well under a second.
"""
from __future__ import annotations

import math

_CIRCLE = (24.0, 22.0, 18.0)
_COUNTS = (7, 13, 25, 31)


def _project():
    """A 2:1 slope, toe (10, 0), crest (30, 10), with two loads whose ends
    fall inside slices: a uniform 20 kPa strip on the crest from 31.3 to
    38.7, and a trapezoid from 12.1 (5 kPa) to 26.9 (35 kPa) laid on the
    face, vertical."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.loads import (DistributedLoad, LoadDistribution,
                                LoadOrientation)
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    p = Project("strips")
    ext = Polyline(vertices=[Vertex(x, y) for x, y in (
        (-10, -10), (60, -10), (60, 10), (30, 10), (10, 0), (-10, 0))],
        closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=10.0,
                                                 friction_angle=30.0))]
    p.add_distributed_load(DistributedLoad(
        start=Vertex(31.3, 10.0), end=Vertex(38.7, 10.0), magnitude_1=20.0,
        distribution=LoadDistribution.CONSTANT,
        orientation=LoadOrientation.VERTICAL))
    p.add_distributed_load(DistributedLoad(
        start=Vertex(12.1, 1.05), end=Vertex(26.9, 8.45), magnitude_1=5.0,
        magnitude_2=35.0, distribution=LoadDistribution.TRAPEZOIDAL,
        orientation=LoadOrientation.VERTICAL))
    return p


def _integral(load, a, b):
    """The vertical force of ``load`` over ``[a, b]``: the trapezium of its
    linear pressure between the two abscissae it covers, by hand."""
    x1, x2 = load.start.x, load.end.x
    lo, hi = max(min(x1, x2), a), min(max(x1, x2), b)
    if hi <= lo:
        return 0.0
    m2 = load.magnitude_2 if load.magnitude_2 is not None else load.magnitude_1

    def p(x):
        return load.magnitude_1 + (m2 - load.magnitude_1) * (x - x1) / (x2 - x1)
    return 0.5 * (p(lo) + p(hi)) * (hi - lo)


def _slices(n, on=True):
    from ogr_slip2d import slicer
    from ogr_slip2d.surface import SlipCircle
    cx, cy, r = _CIRCLE
    saved = slicer.LOAD_BY_STRETCHES
    slicer.LOAD_BY_STRETCHES = on
    try:
        p = _project()
        sl = slicer.slice_surface(p, SlipCircle(centre_x=cx, centre_y=cy,
                                                radius=r), num_slices=n)
    finally:
        slicer.LOAD_BY_STRETCHES = saved
    assert sl is not None
    return p, sl


class TestTheWitness:
    def test_load_ends_fall_inside_slices(self):
        p, sl = _slices(13)
        ends = [x for ld in p.distributed_loads for x in (ld.start.x,
                                                         ld.end.x)]
        inside = [x for x in ends for s in sl.slices
                  if s.base_x_left + 1e-6 < x < s.base_x_right - 1e-6]
        assert len(inside) >= 2, inside


class TestEachSliceCarriesItsIntegral:
    def test_per_slice_and_per_load(self):
        for n in _COUNTS:
            p, sl = _slices(n)
            for i, s in enumerate(sl.slices):
                a, b = s.base_x_left, s.base_x_right
                want = {ld.id: _integral(ld, a, b)
                        for ld in p.distributed_loads}
                got = {pid: fv for pid, _act, fv, _fh, _y in s.load_parts}
                for lid, w in want.items():
                    assert abs(got.get(lid, 0.0) - w) <= 1e-9 * max(1.0, w), (
                        n, i, lid, got.get(lid), w)
                total = sum(want.values())
                assert abs((s.weight - s.soil_weight) - total) <= 1e-9 * max(
                    1.0, total), (n, i)
                assert abs(s.surface_pressure * (b - a) - total) <= 1e-9 * max(
                    1.0, total), (n, i)


class TestTheMassCarriesTheSameTotal:
    def test_whatever_the_number_of_slices(self):
        totals = []
        for n in _COUNTS:
            p, sl = _slices(n)
            a, b = sl.slices[0].base_x_left, sl.slices[-1].base_x_right
            want = sum(_integral(ld, a, b) for ld in p.distributed_loads)
            got = sum(s.weight - s.soil_weight for s in sl.slices)
            assert math.isclose(got, want, rel_tol=1e-12), (n, got, want)
            totals.append(got)
        assert max(totals) - min(totals) <= 1e-9 * max(totals), totals

    def test_the_midpoint_rule_did_not(self):
        """Rule 7, and the defect: with the switch off the total depends on
        the slicing."""
        totals = [sum(s.weight - s.soil_weight for s in _slices(n, False)[1].slices)
                  for n in _COUNTS]
        assert max(totals) - min(totals) > 1e-3 * max(totals), totals


class TestAWholeLoadDoesNotMove:
    def test_a_load_over_every_slice(self):
        """A strip wider than the mass: every slice is under it whole, and
        the two rules agree to rounding."""
        from ogr_core.geometry import Vertex
        from ogr_core.loads import (DistributedLoad, LoadDistribution,
                                    LoadOrientation)
        from ogr_slip2d import slicer
        from ogr_slip2d.surface import SlipCircle
        cx, cy, r = _CIRCLE
        out = []
        for on in (False, True):
            p = _project()
            p.distributed_loads = [DistributedLoad(
                start=Vertex(-10.0, 0.0), end=Vertex(60.0, 0.0),
                magnitude_1=7.0, distribution=LoadDistribution.CONSTANT,
                orientation=LoadOrientation.VERTICAL)]
            saved = slicer.LOAD_BY_STRETCHES
            slicer.LOAD_BY_STRETCHES = on
            try:
                sl = slicer.slice_surface(p, SlipCircle(
                    centre_x=cx, centre_y=cy, radius=r), num_slices=25)
            finally:
                slicer.LOAD_BY_STRETCHES = saved
            out.append([s.weight for s in sl.slices])
        for a, b in zip(*out):
            assert abs(a - b) <= 1e-12 * a


# ----------------------------------------------------------------------
_B = 0.7


def _undrained(p, *materials):
    """Every load of ``p`` creates excess, and ``materials`` answer it."""
    p.settings.groundwater.excess_pore_pressure = True
    for ld in p.distributed_loads:
        ld.creates_excess_pore_pressure = True
    for m in materials:
        m.b_bar = _B
    return p


def _check_excess(p, slices, factors=None):
    """B̄·(the load on the slice)/(its width), by hand, slice by slice; the
    number of slices a load covers only in part."""
    partly = 0
    for i, s in enumerate(slices):
        a, b = s.base_x_left, s.base_x_right
        want = 0.0
        for ld in p.distributed_loads:
            want += (factors or {}).get(ld.id, 1.0) * _integral(ld, a, b)
            partly += any(a + 1e-6 < x < b - 1e-6
                          for x in (ld.start.x, ld.end.x))
        want *= _B / (b - a)
        assert abs(s.excess_pore_pressure - want) <= 1e-9 * max(1.0, want), (
            i, s.excess_pore_pressure, want)
    return partly


class TestTheExcessIsTheMeanOverTheSlice:
    def test_on_every_slice(self):
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipCircle
        cx, cy, r = _CIRCLE
        for n in _COUNTS:
            p = _project()
            _undrained(p, p.materials[0])
            sl = slice_surface(p, SlipCircle(centre_x=cx, centre_y=cy,
                                             radius=r), num_slices=n)
            assert _check_excess(p, sl.slices) >= 2, n

    def test_with_the_factors_of_a_design_standard(self):
        from ogr_core.project.design_factors import prepare_analysis_project
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipCircle
        cx, cy, r = _CIRCLE
        p = _project()
        _undrained(p, p.materials[0])
        ds = p.settings.design_standard
        ds.enabled = True
        ds.apply_preset("eurocode7_da1c1")
        work, _rep = prepare_analysis_project(p)
        sl = slice_surface(work, SlipCircle(centre_x=cx, centre_y=cy,
                                            radius=r), num_slices=13)
        factors = {k: v[2] for k, v in sl.load_factors.items()}
        assert any(f != 1.0 for f in factors.values()), (
            factors, "the premise: a load is factored")
        assert _check_excess(work, sl.slices, factors) >= 2

    def test_on_a_base_that_takes_the_weaker_side_of_a_contact(self):
        from ogr_core.geometry import Vertex
        from ogr_core.loads import (DistributedLoad, LoadDistribution,
                                    LoadOrientation)
        from ogr_slip2d.slicer import slice_surface
        import test_base_on_contact_v1462 as C
        p, _ = C._block((50.0, 40.0, 20.0), (5.0, 10.0, 20.0), 30.0, 10.0)
        p.add_distributed_load(DistributedLoad(
            start=Vertex(41.3, 30.0), end=Vertex(58.9, 30.0),
            magnitude_1=60.0, distribution=LoadDistribution.CONSTANT,
            orientation=LoadOrientation.VERTICAL))
        _undrained(p, C._materials(p)["Lower"])
        sl = slice_surface(p, C._flat_on(30.0, 10.0), num_slices=13)
        on = C._on_contact(sl, 10.0)
        assert {s.material.name for s in on} == {"Lower"}, "the premise"
        assert _check_excess(p, on) >= 2
