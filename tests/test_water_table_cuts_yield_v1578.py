# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.578 (D545) — a crossing of the water table is a cut that YIELDS when the
mandatory cuts do not fit in the number of slices; material contacts and a
vertical stretch of the water table stay mandatory.

Until 0.1.577 every crossing of a material boundary or of the water table was
a mandatory slice boundary, and a surface with more of them than slices was
refused. Problem 96 of the reference's slope stability verification manual
(rapid drawdown, 12 slices, eleven vertical material contacts) was refused
that way at the drawn-down level, where that level crosses the surface twice:
13 mandatory cuts for 12 slices. The reference slices it in its 12 slices,
from contact to contact, and gives Bishop 1.4434.

The reference (rule 1), measured over its own critical surfaces in the bank
(``_auditoria/P11c/d545_cortes_freatico.*``): it puts a slice boundary on 535
of 541 crossings of a material boundary but on only 39 of 95 crossings of the
water table, and it always uses exactly the slices asked for. The crossing of
the water table is not, for it, a mandatory cut. Switch
``slicer.WATER_TABLE_CUTS_YIELD``.

The invariants:

* with more cuts than slices, the surface is sliced without the water-table
  crossings and with every material contact as a boundary (it was refused);
* where they fit, the slicing is bit for bit the switch-off slicing: only
  surfaces refused until this version change (on the bank, 872 critical,
  optimised and published surfaces of 250 models, none moved:
  ``_auditoria/P11c/ab_d545.log``);
* a vertical stretch of the water table stays mandatory (D541);
* if the material contacts alone do not fit either, still refused.

Cost: a handful of slicings of a synthetic block. Well under 1 s.
"""
from __future__ import annotations

import math

_CONTACTS = (30.0, 40.0, 50.0, 60.0, 70.0)
_CIRCLE = (50.0, 50.0, math.sqrt(25.0 ** 2 + 30.0 ** 2))   # ground at x = 25, 75


def _block(water_table):
    """A 100 x 20 block, ground at y = 20, five VERTICAL material contacts and
    a water table given as a list of points."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    p = Project("d545")
    ext = Polyline(vertices=[Vertex(0, 0), Vertex(100, 0), Vertex(100, 20),
                             Vertex(0, 20)], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    for x in _CONTACTS:
        p.add_boundary(Boundary(polyline=Polyline(
            vertices=[Vertex(x, 0), Vertex(x, 20)], closed=False),
            btype=BoundaryType.MATERIAL))
    p.add_boundary(Boundary(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in water_table], closed=False),
        btype=BoundaryType.WATER_TABLE))
    p.materials = [Material(name="soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=10.0,
                                                 friction_angle=30.0))]
    return p


def _circle():
    from ogr_slip2d.surface import SlipCircle
    cx, cy, r = _CIRCLE
    return SlipCircle(centre_x=cx, centre_y=cy, radius=r)


def _bounds(p, n, yield_=None):
    """The slice boundaries of the circle with ``n`` slices, or None. With
    ``yield_`` None the module's switch as it ships."""
    import ogr_slip2d.slicer as S
    old = S.WATER_TABLE_CUTS_YIELD
    if yield_ is not None:
        S.WATER_TABLE_CUTS_YIELD = yield_
    try:
        sl = S.slice_surface(p, _circle(), num_slices=n)
    finally:
        S.WATER_TABLE_CUTS_YIELD = old
    if sl is None:
        return None
    out = [s.x_centre - 0.5 * s.width for s in sl.slices]
    out.append(sl.slices[-1].x_centre + 0.5 * sl.slices[-1].width)
    return out


def _has(bounds, x, tol=1e-6):
    return any(abs(b - x) <= tol for b in bounds)


#: a flat water table at y = 13 crosses the circle twice, at 50 -/+ 12.49
_FLAT = [(0.0, 13.0), (100.0, 13.0)]


class TestTheWaterTableYields:

    def test_the_fixture_crosses_five_contacts_and_the_water_table_twice(self):
        cx, cy, r = _CIRCLE
        wt = cx - math.sqrt(r * r - (cy - 13.0) ** 2), cx + math.sqrt(r * r - (cy - 13.0) ** 2)
        assert 30.0 < wt[0] < 40.0 and 60.0 < wt[1] < 70.0
        assert all(25.0 < x < 75.0 for x in _CONTACTS)
        # with the water table as a mandatory cut: 5 + 2 cuts, 8 segments
        assert _bounds(_block(_FLAT), 7, yield_=False) is None

    def test_six_slices_cut_at_the_contacts_and_not_at_the_water(self):
        b = _bounds(_block(_FLAT), 6)
        assert b is not None, "refused although the contacts fit in six slices"
        assert len(b) == 7
        for x in _CONTACTS:
            assert _has(b, x), (x, b)
        cx, cy, r = _CIRCLE
        for x in (cx - math.sqrt(r * r - 37.0 ** 2), cx + math.sqrt(r * r - 37.0 ** 2)):
            assert not _has(b, x, 1e-3), (x, b)

    def test_the_switch_off_refuses_the_same_surface(self):
        assert _bounds(_block(_FLAT), 6, yield_=False) is None

    def test_where_the_cuts_fit_the_slicing_does_not_move(self):
        p = _block(_FLAT)
        for n in (8, 12, 25, 40):
            on, off = _bounds(p, n), _bounds(p, n, yield_=False)
            assert on is not None and on == off, n

    def test_where_they_fit_the_water_table_is_still_cut(self):
        b = _bounds(_block(_FLAT), 25)
        cx, cy, r = _CIRCLE
        assert _has(b, cx + math.sqrt(r * r - 37.0 ** 2), 1e-6), b

    def test_the_contacts_alone_not_fitting_is_still_a_refusal(self):
        assert _bounds(_block(_FLAT), 5) is None


class TestAVerticalStretchOfTheWaterTableStaysMandatory:
    """D541: the vertical step at x = 45 (from y = 10 to 12) is crossed by the
    base (11.27 there) and is a cut; the crossing at x = 59 of the stretch at
    y = 12 is the one that yields."""

    _STEP = [(0.0, 10.0), (45.0, 10.0), (45.0, 12.0), (100.0, 12.0)]

    def test_seven_slices_keep_the_step_and_drop_the_crossing(self):
        b = _bounds(_block(self._STEP), 7)
        assert b is not None
        assert _has(b, 45.0), b
        assert not _has(b, 59.0, 1e-3), b
        for x in _CONTACTS:
            assert _has(b, x), (x, b)

    def test_without_room_for_the_step_it_is_refused(self):
        # 5 contacts + the step = 7 segments: six slices cannot hold them,
        # and the step does not yield
        assert _bounds(_block(self._STEP), 6) is None
