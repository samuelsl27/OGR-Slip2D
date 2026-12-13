# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D537 (v0.1.564): in the Ordinary Method the water in a tension crack drives
the mass and stays out of the base normal of the slice it pushes on.

The invariants
--------------
1. The base normal of every slice is the resolution of the forces on its
   body and top only: on a dry slope with a water-filled crack, the
   method's own total normal is ``W cos(a)`` on every slice, the wall slice
   included, on the circle and on the general moment path of a polyline.
   The crack's thrust pushes on the wall, a SIDE of the end slice, and the
   method neglects the forces on the sides of its slices (USACE EM
   1110-2-1902, 2003, C-3 b; its N is Eq. C-12 / C-14, body and top).
2. The thrust still drives the mass: on the circle the factor is the
   closed sum ``sum(c l + W cos a tan phi) / (sum W arm + F_w (y_c - y_w) /
   R)``, written out here from the slices and the crack's force, and the
   filled crack gives a lower factor than the dry one.
3. ``methods.ordinary.CRACK_THRUST_OUT_OF_NORMAL`` off puts the thrust back
   on the wall slice's base (rule 7: the factor moves), and with a dry
   crack the switch moves nothing, bit for bit.

The references (rule 1)
-----------------------
The closed form above (Fellenius 1936; EM 1110-2-1902, Eq. C-12 with the
crack's moment on the driving side). And the reference program on ACADS
1(b) (Giam & Donald 1989), with the crack depth of its own model (3.87031
m) and its own Fellenius circle, 25 slices: 1.52083 in its results file,
which stores N = W cos(a) on the wall slice (51.98 kN/m for W = 94.86 and
a = 56.8 deg). Until v0.1.563 OGR gave 1.50948 there, -0.75 %, with that
base in tension.

Cost: a few 25-slice circles, well under a second.
"""
from __future__ import annotations

import math

_CREST = 35.0
_CRACK_DEPTH = 25.0 - 21.12969
_CIRCLE = (38.352260915115, 40.29697224258, 18.174154639586)
_REFERENCE = 1.52083
_CACHE: dict = {}


def _project(filled=True):
    """ACADS 1(b): the slope of 1(a), c' = 32 kPa, phi' = 10 deg,
    gamma = 20, and a tension crack boundary 3.87031 m below the ground
    (the reference program's model of the problem)."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.geometry.tension_crack import (TensionCrackProperties,
                                                 WaterLevelMode)
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    z = _CRACK_DEPTH
    ext = Polyline(vertices=[
        Vertex(20, 20), Vertex(70, 20), Vertex(70, _CREST),
        Vertex(50, _CREST), Vertex(30, 25), Vertex(20, 25)], closed=True)
    ext.ensure_ccw()
    p = Project("ACADS 1(b)")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(20, 25 - z), Vertex(30, 25 - z),
        Vertex(50, _CREST - z), Vertex(70, _CREST - z)], closed=False),
        btype=BoundaryType.TENSION_CRACK))
    p.materials = [Material(name="Soil", unit_weight=20.0,
                            strength=MohrCoulomb(cohesion=32.0,
                                                 friction_angle=10.0))]
    p.tension_crack_properties = TensionCrackProperties(
        mode=WaterLevelMode.FILLED if filled else WaterLevelMode.DRY)
    p.settings.methods.num_slices = 25
    return p


def _surface(polyline=False):
    from ogr_slip2d.surface import SlipCircle
    cx, cy, r = _CIRCLE
    circle = SlipCircle(centre_x=cx, centre_y=cy, radius=r)
    if not polyline:
        return circle
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface
    sl = slice_surface(_project(False), circle, num_slices=20)
    pts = [(sl.slices[0].base_x_left, sl.slices[0].base_y_left)]
    pts += [(s.base_x_right, s.base_y_right) for s in sl.slices]
    return SlipSurface(polyline=Polyline([Vertex(x, y) for x, y in pts]))


def _run(filled=True, on=True, polyline=False):
    key = (filled, on, polyline)
    if key in _CACHE:
        return _CACHE[key]
    from ogr_slip2d.methods import method_registry, ordinary
    from ogr_slip2d.slicer import slice_surface
    p = _project(filled)
    surf = _surface(polyline)
    saved = ordinary.CRACK_THRUST_OUT_OF_NORMAL
    ordinary.CRACK_THRUST_OUT_OF_NORMAL = on
    try:
        sl = slice_surface(p, surf, num_slices=25)
        res = method_registry()["ordinary_fellenius"]().compute_fos(
            p, surf, sl)
    finally:
        ordinary.CRACK_THRUST_OUT_OF_NORMAL = saved
    _CACHE[key] = (sl, res)
    return sl, res


class TestTheWitness:
    def test_the_crack_pushes_on_the_wall_slice(self):
        sl, _res = _run()
        assert sl.tension_crack_force > 0.0
        wet = [i for i, s in enumerate(sl.slices)
               if getattr(s, "water_force_h", 0.0)]
        assert len(wet) == 1, wet
        # The wall is the upslope end, behind the crest.
        assert wet[0] == len(sl.slices) - 1, wet


class TestTheNormalLeavesTheThrustOut:
    def test_every_base_normal_is_w_cos_a(self):
        for polyline in (False, True):
            sl, res = _run(polyline=polyline)
            for i, (s, n) in enumerate(zip(sl.slices,
                                           res.details["solved_base_normal"])):
                want = s.weight * math.cos(s.base_angle)
                assert abs(n - want) <= 1e-9 * max(1.0, s.weight), (
                    polyline, i, n, want)
            assert res.details["negative_effective_normal"] == 0, polyline

    def test_with_the_switch_off_the_wall_slice_takes_it(self):
        """The thrust resolved on the steep wall base takes
        ``F_w sin(a)`` off its normal, the reading of v0.1.563 and before;
        on the circle that is enough to put it in tension."""
        for polyline in (False, True):
            sl, res = _run(on=False, polyline=polyline)
            s = sl.slices[-1]
            n = res.details["solved_base_normal"][-1]
            want = (s.weight * math.cos(s.base_angle)
                    - sl.tension_crack_force * abs(math.sin(s.base_angle)))
            assert abs(n - want) <= 1e-9 * s.weight, (polyline, n, want)
        assert _run(on=False)[1].details["solved_base_normal"][-1] < 0.0


class TestTheThrustStillDrives:
    def test_the_factor_is_the_closed_sum(self):
        sl, res = _run()
        cx, cy, r = _CIRCLE
        tan_phi = math.tan(math.radians(10.0))
        num = sum(32.0 * s.base_length
                  + s.weight * math.cos(s.base_angle) * tan_phi
                  for s in sl.slices)
        den = sum(s.weight * s.weight_arm_ratio for s in sl.slices)
        # The crack is behind the crest, upslope of the centre: its push
        # turns the mass the way the weight does.
        den = abs(den) + (sl.tension_crack_force
                          * (cy - sl.tension_crack_arm) / r)
        assert math.isclose(res.fos, num / den, rel_tol=1e-10), (
            res.fos, num / den)

    def test_a_filled_crack_is_worse_than_a_dry_one(self):
        assert _run()[1].fos < _run(filled=False)[1].fos * 0.99

    def test_the_reference_program_on_acads_1b(self):
        """Its results file: 1.52083 on this circle, five digits."""
        fos = _run()[1].fos
        assert abs(fos - _REFERENCE) <= 5e-6 + 1e-5 * _REFERENCE, fos


class TestTheSwitch:
    def test_it_moves_the_factor(self):
        """Rule 7: with the thrust on the wall base the factor is 0.75 %
        lower, the friction it took."""
        on, off = _run()[1].fos, _run(on=False)[1].fos
        assert off < on * (1.0 - 5e-3), (on, off)

    def test_a_dry_crack_does_not_move_by_a_bit(self):
        for polyline in (False, True):
            a = _run(filled=False, on=True, polyline=polyline)[1]
            b = _run(filled=False, on=False, polyline=polyline)[1]
            assert a.fos == b.fos, polyline
            assert a.base_shear_strength == b.base_shear_strength
