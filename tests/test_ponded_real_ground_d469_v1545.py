# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D469 (v0.1.545) — the ponded water on a slice whose top holds a vertex of the
ground is the water that stands over the REAL ground, not over the chord of
the top.

The invariant
-------------
Where there is no free water over any stretch of the ground, no slice carries
any; and where there is, a slice carries ``γw·∫(level − ground) dx`` of it,
the column that stands over its own top (hydrostatics: the pressure ``γw·d``
normal to the ground, Duncan, Wright and Brandon 2014, §3.4.4–3.4.5).

Until 0.1.544 the slicer read the depth at the slice centre over the CHORD of
its top. A top that bends (a step, a corner) has a chord that passes below the
ground on one side, and the water level there could stand above the chord
while standing below the ground:

* the block of the ficha (a step from 10 to 20 at x = 50, the water table at
  5 in front of it and at 17 behind, no free water anywhere): with 97 slices
  the slice from 49.83 to 50.34 read 2 m of water, 196.2 kN/m toward +x and
  10.15 of water weight; 36 of the 101 slicings from 20 to 120 slices carried
  some; Spencer 2.6128 for the 2.3175 without it, +12.7 %, on the unsafe
  side;
* bank problem 059 (its published circle, 50 slices): slice 28 holds the
  corner (−10, 0) where the water table lies on the ground, and carried
  0.888 lbf/ft and 5.70 of water weight that are not there.

Since 0.1.545 such a slice integrates its water along the ground, by the
integration Sarma's wedges already used (``ogr_slip2d.ponded_top``). Checked
here, against identities (rule 1) and never against a snapshot:

* the block: no slice carries ponded water, with 30, 31 and 97 slices and in
  every slicing from 20 to 120; and its Spencer factor is the one with the
  ponded water taken out of the slicer altogether, bit for bit;
* problem 059: no slice of its published circle carries any;
* the submerged slope of problem 70 on a polyline (``test_ponded_water_v161``):
  for every slice, ``W + water − u·b`` is the buoyant ``W'`` of the same slice
  in the buoyant model, which with the chord failed by 4.35 lbf/ft on the slice
  of the crest corner (105, 45); and that slice's water is ``γw·∫(75 − y) dx``
  over the two stretches of its top, worked out here by hand;
* control: a slice with no vertex of the ground inside its top is loaded as
  before, bit for bit (``to_dict`` of the slices of the switch off);
* ``slicer.PONDED_WATER_ON_REAL_GROUND`` moves the factor (rule 7).

Cost: a few hundred slicings of small models; about 1 s.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

_MASS = [(40, 10), (55, 5), (80, 13), (90, 20)]


def _block():
    """The block of D468 with the water table that rises behind the face
    (5 in front of it, below its foot; 17 behind, below the ground there)."""
    import test_interior_face_ponded_d468_v1519 as D468
    return D468._model(from_face=True)


def _surface():
    import test_interior_face_ponded_d468_v1519 as D468
    return D468._surface()


def _cut(p, s, n):
    from ogr_slip2d.slicer import slice_surface
    v = slice_surface(p, s, num_slices=n)
    assert v is not None, n
    return v


def _switch(on, fn):
    from ogr_slip2d import slicer
    saved = slicer.PONDED_WATER_ON_REAL_GROUND
    slicer.PONDED_WATER_ON_REAL_GROUND = on
    try:
        return fn()
    finally:
        slicer.PONDED_WATER_ON_REAL_GROUND = saved


def _wet(slices, floor=0.0):
    return [(s.index, s.water_force_h, s.water_weight, s.pond_force_h)
            for s in slices
            if max(abs(s.water_force_h), abs(s.water_weight),
                   abs(s.pond_force_h)) > floor]


def _spencer(p, s, n):
    from ogr_slip2d import Spencer
    return Spencer(tolerance=1e-10).compute_fos(p, s, _cut(p, s, n)).fos


class TestNoFreeWaterNoWater:
    def test_the_block_whatever_the_slices(self):
        p, s = _block(), _surface()
        wet = {n: _wet(_cut(p, s, n)) for n in range(20, 121)}
        assert not any(wet.values()), {n: w for n, w in wet.items() if w}

    def test_the_block_factor_is_the_one_without_ponded_water(self):
        from ogr_slip2d import slicer
        p, s = _block(), _surface()
        on = _spencer(p, s, 97)
        saved = slicer._apply_ponded_water
        slicer._apply_ponded_water = lambda *a, **k: None
        try:
            none = _spencer(p, s, 97)
        finally:
            slicer._apply_ponded_water = saved
        assert on == none, (on, none)

    def test_the_switch_moves_the_factor(self):
        """Rule 7: with the chord, the phantom 196.2 kN/m pushes the mass
        back into the slope and raises Spencer by 12.7 % with 97 slices,
        2.6128 for 2.3175: on the unsafe side.

        v0.1.546 (D474) -- measured on the slicing of 0.1.545, with
        ``slicer.DRY_FACE_CUTS`` off: since then the dry face of this block
        is a slice boundary, no top holds its step, and this switch has
        nothing left to move here (2.3277 either way with 97 slices; the
        witness on the slicing of today is the corner of problem 059,
        below). The switch still governs every slice whose top holds a
        vertex of the ground that is not a vertical face.

        v0.1.572 (D541) -- and with ``slicer.VERTICAL_CONTACT_CUTS`` off
        too: this block's water table drops vertically at the face (17
        behind, 5 in front), the base crosses that vertical stretch, and
        since 0.1.572 a crossing of a vertical stretch is a cut. With it on,
        the face is a boundary again and the switch has nothing to move
        (2.3277 either way); with both off, the slicing of 0.1.545 and its
        2.3175 / 2.6128 come back."""
        from ogr_slip2d import slicer
        p, s = _block(), _surface()
        saved = slicer.DRY_FACE_CUTS, slicer.VERTICAL_CONTACT_CUTS
        slicer.DRY_FACE_CUTS = False
        slicer.VERTICAL_CONTACT_CUTS = False
        try:
            on = _spencer(p, s, 97)
            off = _switch(False, lambda: _spencer(p, s, 97))
        finally:
            slicer.DRY_FACE_CUTS, slicer.VERTICAL_CONTACT_CUTS = saved
        assert off > on * 1.1, (on, off)

    def test_problem_059_published_circle(self):
        """Through the search's door, as the bank measures it (see
        ``test_lambda_closure_v1180._evaluate``)."""
        import test_lambda_closure_v1180 as T

        def wet():
            # the water table lies on the ground over the bench: rounding
            # leaves some 1e-13 there, which is not the defect
            return _wet(T._evaluate(T.TOL_FICHA).slices, 1e-9)
        now = wet()
        assert not now, now
        old = _switch(False, wet)
        assert [w[0] for w in old] == [28], old      # the witness


class TestTheWaterThatStandsThere:
    def _models(self):
        import test_ordinary_ponded_v1217 as T
        import test_ponded_water_v161 as V
        return V, T._polyline()

    def test_every_slice_balances_with_the_buoyant_model(self):
        """Duncan, Wright and Brandon (2014), §14.6: total weights with the
        water's pressures, or buoyant weights without them. Slice by slice,
        the vertical forces are the same: W + water − u·b = W'."""
        V, surf = self._models()
        buoy = _cut(V.buoyant(), surf, 50).slices
        pond = _cut(V.ponded(75.0), surf, 50).slices
        bad = [(a.index, a.weight + a.water_weight - a.pore_pressure * a.width
                - b.weight) for a, b in zip(pond, buoy)
               if not math.isclose(a.weight + a.water_weight
                                   - a.pore_pressure * a.width, b.weight,
                                   rel_tol=1e-9)]
        assert not bad, bad

    def test_the_corner_slice_by_hand(self):
        V, surf = self._models()
        p = V.ponded(75.0)
        gw = p.settings.groundwater.pore_fluid_unit_weight
        s = next(x for x in _cut(p, surf, 50).slices
                 if x.base_x_left < 105.0 < x.base_x_right)
        # the top: from the slope at its left side up to the crest corner
        # (105, 45), then the flat crest; the water at 75 over both
        xl, yl, xr = s.base_x_left, s.top_y_left, s.base_x_right
        want = gw * ((105.0 - xl) * (75.0 - 0.5 * (yl + 45.0))
                     + (xr - 105.0) * (75.0 - 45.0))
        assert math.isclose(s.water_weight, want, rel_tol=1e-12), \
            (s.water_weight, want)
        # the thrust is the slope stretch's, γw·d̄·Δy; the crest adds none
        thrust = gw * (75.0 - 0.5 * (yl + 45.0)) * (45.0 - yl)
        assert math.isclose(s.water_force_h, thrust, rel_tol=1e-12), \
            (s.water_force_h, thrust)
        assert s.pond_force_h == s.water_force_h

    def test_control_slices_without_a_vertex_as_before(self):
        V, surf = self._models()
        p = V.ponded(75.0)
        on = _cut(p, surf, 50).slices
        off = _switch(False, lambda: _cut(p, surf, 50).slices)
        moved = [a.index for a, b in zip(on, off)
                 if a.to_dict() != b.to_dict()]
        corner = [s.index for s in on
                  if s.base_x_left < 105.0 < s.base_x_right
                  or s.base_x_left < 30.0 < s.base_x_right]
        assert moved == corner, (moved, corner)
