# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The force-equilibrium family solves the mass sliding the way it says
(v0.1.653, D581).

INVARIANT. A converged factor of Corps of Engineers #1 and #2,
Lowe-Karafiath and Janbu Generalized belongs to the sense of sliding the
method publishes (``slide_sign``). Where that sense has no root the surface
has no factor and says why; the root of the opposite sense, a mass sliding
uphill, is not an answer.

* Identity (statics, written here and not borrowed from the module): over the
  whole mass the weight, the water on the ground, the published normals and
  the published strength over F, pushing AGAINST the declared sense, sum to
  zero. The uphill solutions left a quarter to a half of it open.
* External: the submerged slope of Duncan and Wright (2005) Fig. 6.27. Total
  interslice forces under deep water are the convention EM 1110-2-1902
  (2003), G-8, warns about; with effective ones the same methods, on the same
  circle, agree with Spencer.
"""
from __future__ import annotations

import contextlib
import math

FAMILY = ("corps_engineers_1", "corps_engineers_2", "lowe_karafiath",
          "janbu_generalized")
#: The circle on which total forces had a root uphill and none downhill,
#: the methods that had it there and the factor each one gave.
CIRCLE = (50.0, 60.0, 50.0)
HAD_IT = {"corps_engineers_1": 1.488, "lowe_karafiath": 1.848,
          "janbu_generalized": 2.153}
#: One that solves with every method, dry.
DRY_CIRCLE = (49.42, 88.56, 76.08)
WIDTH = 140.0


def _solve(mid, circle, water_y=None, mirrored=False, forces="total"):
    """``(result, slices)`` on the slope of Duncan and Wright (2005) Fig.
    6.27 [ft, lb], as published or reflected about a vertical line."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipCircle

    def x(v):
        return WIDTH - v if mirrored else v
    p = Project("Duncan and Wright 2005, fig. 6.27")
    ground = Polyline(vertices=[Vertex(x(a), b) for a, b in (
        (0, 0), (140, 0), (140, 45), (105, 45), (30, 15), (0, 15))],
        closed=True)
    ground.ensure_ccw()
    p.add_boundary(Boundary(polyline=ground, btype=BoundaryType.EXTERNAL))
    if water_y is not None:
        p.add_boundary(Boundary(polyline=Polyline(vertices=[
            Vertex(-10, water_y), Vertex(150, water_y)], closed=False),
            btype=BoundaryType.WATER_TABLE))
    soil = Material(name="Soil", unit_weight=128.0, sat_unit_weight=128.0,
                    use_sat_unit_weight=True,
                    strength=MohrCoulomb(cohesion=100.0, friction_angle=20.0),
                    pore_pressure=PorePressureType.WATER_TABLE)
    p.materials = [soil]
    p.assign_material_at(*p.resolve_regions()[0].centroid(), soil.id)
    p.settings.groundwater.pore_fluid_unit_weight = 62.4
    cx, cy, r = circle
    c = SlipCircle(centre_x=x(cx), centre_y=cy, radius=r)
    sl = slice_surface(p, c, num_slices=25)
    kw = {"interslice_forces": forces} if mid in FAMILY else {}
    return method_registry()[mid](**kw).compute_fos(p, c, sl), sl


def _open(res, slices) -> float:
    """What the horizontal balance of the whole mass leaves open, over the
    largest of its two sides. +1 in ``slide_sign`` is a mass moving to -x,
    so its strength pushes it to +x."""
    sense = res.details["slide_sign"]
    push, hold = [], []
    for s, n, t in zip(slices, res.base_normal_force,
                       res.base_shear_strength):
        a = s.base_angle
        push.append(getattr(s, "water_force_h", 0.0) - n * math.sin(a))
        hold.append(sense * t / res.fos * math.cos(a))
    return abs(math.fsum(push + hold)) / max(abs(math.fsum(push)),
                                             abs(math.fsum(hold)))


@contextlib.contextmanager
def _either_sense():
    """The rule up to v0.1.652: the first of the two mirrors with a root."""
    import ogr_slip2d.methods.modified_swedish as ms
    was = ms.SOLVE_IN_SLIDE_SENSE
    ms.SOLVE_IN_SLIDE_SENSE = False
    try:
        yield
    finally:
        ms.SOLVE_IN_SLIDE_SENSE = was


class TestTheSubmergedCircle:
    def test_without_a_root_in_its_sense_it_has_no_factor_and_says_why(self):
        for mirrored in (False, True):
            for mid in ("corps_engineers_1", "lowe_karafiath"):
                r, _s = _solve(mid, CIRCLE, 105.0, mirrored)
                assert (r.converged, r.reason) == (
                    False, "no_force_bracket"), (mid, mirrored)
                assert "no F-bracket" in r.error_message, r.error_message
            # its outer iteration is the one that says it
            r, _s = _solve("janbu_generalized", CIRCLE, 105.0, mirrored)
            assert not r.converged and r.reason and r.error_message, mirrored

    def test_with_effective_forces_it_agrees_with_spencer(self):
        """So the circle does slide, downhill, and the refusal is that of
        the convention of total forces. Corps #2 is not in it: under water
        its inclination is that of the free surface, a rule for TOTAL forces
        (v0.1.590), and it had no root uphill on this circle."""
        spencer, _s = _solve("spencer", CIRCLE, 105.0)
        assert spencer.converged
        for mid in HAD_IT:
            for mirrored in (False, True):
                r, _s = _solve(mid, CIRCLE, 105.0, mirrored, "effective")
                assert r.converged, mid
                assert abs(r.fos / spencer.fos - 1) < 0.05, (mid, r.fos)

    def test_what_it_answered_was_a_mass_sliding_uphill(self):
        """Rule 7, and that the identity above can fail."""
        with _either_sense():
            for mid, old in HAD_IT.items():
                r, sl = _solve(mid, CIRCLE, 105.0)
                assert r.converged and abs(r.fos - old) < 2e-3, (mid, r.fos)
                assert _open(r, sl) > 0.25, (mid, _open(r, sl))


class TestEveryFactorIsOfItsSense:
    def test_the_mass_is_in_equilibrium_with_what_is_published(self):
        solved = 0
        for water in (None, 30.0, 105.0):
            for circle in (DRY_CIRCLE, CIRCLE, (70.0, 80.0, 65.0)):
                for mid in FAMILY:
                    for mirrored in (False, True):
                        r, sl = _solve(mid, circle, water, mirrored)
                        if r.converged:
                            solved += 1
                            left = _open(r, sl)
                            assert left < 2e-3, (mid, water, circle, left)
        assert solved >= 40, solved

    def test_a_root_of_its_sense_is_the_same_bit_for_bit(self):
        for mid in FAMILY:
            for mirrored in (False, True):
                new, _s = _solve(mid, DRY_CIRCLE, None, mirrored)
                with _either_sense():
                    old, _s = _solve(mid, DRY_CIRCLE, None, mirrored)
                assert new.converged and new.fos == old.fos, (mid, mirrored)
                assert new.base_normal_force == old.base_normal_force


def _plane(mid, kh, mirrored):
    """``mid`` on a plane through the toe of a 3:1 slope [m, kPa], 25 m high,
    c = 25, phi = 30, gamma = 20: the slope of Loukidis et al. (2003)."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface

    def line(points, closed):
        return Polyline(vertices=[Vertex(-a if mirrored else a, b)
                                  for a, b in points], closed=closed)
    p = Project("Plane")
    ground = line(((-50, -25), (150, -25), (150, 25), (75, 25), (0, 0),
                   (-50, 0)), True)
    ground.ensure_ccw()
    p.add_boundary(Boundary(polyline=ground, btype=BoundaryType.EXTERNAL))
    soil = Material(name="Clay", unit_weight=20.0,
                    strength=MohrCoulomb(cohesion=25.0, friction_angle=30.0))
    p.materials = [soil]
    p.assign_material_at(*p.resolve_regions()[0].centroid(), soil.id)
    p.seismic.enabled, p.seismic.kh = True, kh
    ends = [(0.0, 0.0), (140.0, 25.0)]
    surface = SlipSurface(polyline=line(
        reversed(ends) if mirrored else ends, False))
    return method_registry()[mid](tolerance=1e-9).compute_fos(
        p, surface, slice_surface(p, surface, num_slices=30))


def _wedge(kh, uphill=False):
    """The closed form of that plane: one free body, no iteration."""
    weight = 20.0 * 0.5 * (140.0 - 75.0) * 25.0
    a, length = math.atan2(25.0, 140.0), math.hypot(140.0, 25.0)
    way = -1.0 if uphill else 1.0
    normal = weight * (math.cos(a) - way * kh * math.sin(a))
    return ((25.0 * length + normal * math.tan(math.radians(30.0)))
            / (weight * (kh * math.cos(a) + way * math.sin(a))))


class TestAPlaneUnderAnEarthquake:
    """Where both senses have a root, the one tried first won, so the factor
    depended on which way the slope faced, and on the unsafe side."""

    def test_it_is_the_closed_form_whichever_way_the_slope_faces(self):
        for kh in (0.0, 0.2, 0.5):
            for mid in FAMILY:
                for mirrored in (False, True):
                    r = _plane(mid, kh, mirrored)
                    assert r.converged, (mid, kh, mirrored, r.reason)
                    assert abs(r.fos / _wedge(kh) - 1) < 1e-6, (
                        mid, kh, mirrored, r.fos, _wedge(kh))

    def test_it_was_the_one_of_sliding_uphill_on_one_side_only(self):
        """Rule 7: 2.65 where the closed form is 1.10."""
        up = _wedge(0.5, uphill=True)
        assert up > 2.0 * _wedge(0.5)
        with _either_sense():
            for mid in FAMILY:
                left, right = (_plane(mid, 0.5, m).fos for m in (False, True))
                assert abs(left / up - 1) < 1e-6, (mid, left, up)
                assert abs(right / _wedge(0.5) - 1) < 1e-6, (mid, right)
