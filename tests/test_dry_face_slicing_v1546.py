# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D474 (v0.1.546) — a DRY vertical face of the ground inside the mass is a
slice boundary, and no slice top reads it as a slope.

The invariant
-------------
The top of a slice is the ground over it, and the prescribed-inclination
methods read its inclination as the slope of the ground there (Corps #2,
Krahn 2004 and EM 1110-2-1902 §C-4a; Lowe and Karafiath 1960). A vertical
face of the ground is not a slope: Duncan, Wright and Brandon (2014, §14.5.2
and Fig. 14.18) place slice boundaries "wherever there is a break in the
slope profile", and a vertical face is two of them at one abscissa. On a cut
the face is the side of the slice on its high side, and no top contains it.

Until 0.1.545 the slicer cut only at faces with free water in front of them
(D468). A dry face fell inside a slice whose top was the chord between its
two corners: on the slope of the ficha, a dry 3 m step at x = 26 (no stretch
of the ground steeper than 31.0 deg), that chord read 79.38 deg on the circle
(28; 16) R 13 with 37 slices and 72.18 deg on (34; 22) R 19 with 25. Corps #2
with the average of the slopes of the two slices at each boundary (the rule
Lowe-Karafiath takes since D465) went from 2.309856 to 4.796064 on the first,
and found no bracket of F on the second.

Checked here, on that slope (the ``_step`` of
``test_theta_slope_average_v1536.py``), against the geometry of the ground
itself (rule 1: the slope of the top is the ground's, not a snapshot):

* x = 26 is a slice boundary on both circles, and no slice straddles it;
* no slice top is steeper than the steepest non-vertical stretch of the
  ground, 31.0 deg;
* Corps #2 with the average of the angles (D222, its rule) and with the
  average of the slopes agree within 5 % and are both valid (measured: +0.02 %
  on both circles). The second rule is not a switch of the engine: it is put
  in here by replacing ``_boundary_inclinations``, as the ficha measured it;
* a dry face carries no water: no slice has a horizontal water force;
* control: a slope with no vertical face is sliced bit for bit as with the
  switch off;
* ``slicer.DRY_FACE_CUTS`` moves the slicing and the factor (rule 7): off,
  the face is back inside a slice with its 79.38 deg top and Corps #2 with
  the average of the slopes more than doubles.

Cost: a few slicings and solves of one small model; well under 1 s.
"""
from __future__ import annotations

import math

STEP_X = 26.0
GROUND_STEEPEST = math.degrees(math.atan2(6.0, 10.0))     # (10, 0)-(20, 6)
CIRCLES = (((28.0, 16.0, 13.0), 37), ((34.0, 22.0, 19.0), 25))


def _project(points):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    ext = Polyline(vertices=[Vertex(x, y) for x, y in points], closed=True)
    ext.ensure_ccw()
    p = Project("D474")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=18, strength=MohrCoulomb(
        cohesion=8, friction_angle=28))]
    return p


def _step():
    """The slope of the ficha: a dry vertical 3 m step at x = 26."""
    return _project([(0, -10.0), (70, -10.0), (70, 15), (40, 15), (26, 9),
                     (26, 6), (20, 6), (10, 0), (0, 0)])


def _no_face():
    """The same slope with the step laid back to 45 deg: no vertical face."""
    return _project([(0, -10.0), (70, -10.0), (70, 15), (40, 15), (26, 9),
                     (23, 6), (20, 6), (10, 0), (0, 0)])


def _slices(p, circle, n, dry=True):
    from ogr_slip2d import slicer
    from ogr_slip2d.surface import SlipCircle
    c = SlipCircle(centre_x=circle[0], centre_y=circle[1], radius=circle[2])
    saved = slicer.DRY_FACE_CUTS
    slicer.DRY_FACE_CUTS = dry
    try:
        sl = slicer.slice_surface(p, c, num_slices=n)
    finally:
        slicer.DRY_FACE_CUTS = saved
    assert sl is not None
    return c, sl


def _top_deg(s):
    return math.degrees(math.atan2(s.top_y_right - s.top_y_left,
                                   max(s.width, 1e-9)))


def _corps2(p, c, sl, slopes):
    """Corps #2 on ``sl``; with ``slopes``, the boundaries take the angle of
    the average of the two ground slopes (``slope_average_angles``'s β_k)
    instead of the average of the two angles (D222)."""
    from ogr_slip2d.methods import modified_swedish as ms
    cls = ms.CorpsOfEngineers2

    def by_slopes(self, slices, theta):
        if not theta:
            return []
        return ([theta[0]] + [b for _a, b in ms.slope_average_angles(slices)]
                + [theta[-1]])

    had = "_boundary_inclinations" in cls.__dict__
    keep = cls.__dict__.get("_boundary_inclinations")
    if slopes:
        cls._boundary_inclinations = by_slopes
    try:
        return cls().compute_fos(p, c, sl)
    finally:
        if slopes:
            if had:
                cls._boundary_inclinations = keep
            else:
                del cls._boundary_inclinations


class TestTheDryFaceIsACut:
    def test_the_face_is_a_slice_boundary(self):
        p = _step()
        for circle, n in CIRCLES:
            _c, sl = _slices(p, circle, n)
            assert any(abs(s.base_x_right - STEP_X) < 1e-9
                       for s in sl.slices), circle
            assert not [s for s in sl.slices
                        if s.base_x_left + 1e-9 < STEP_X
                        < s.base_x_right - 1e-9], circle

    def test_no_top_is_steeper_than_the_ground(self):
        p = _step()
        for circle, n in CIRCLES:
            _c, sl = _slices(p, circle, n)
            steepest = max(abs(_top_deg(s)) for s in sl.slices)
            assert steepest <= GROUND_STEEPEST + 1e-9, (circle, steepest)

    def test_corps_two_does_not_depend_on_the_boundary_rule(self):
        p = _step()
        for circle, n in CIRCLES:
            c, sl = _slices(p, circle, n)
            angles = _corps2(p, c, sl, slopes=False)
            slopes = _corps2(p, c, sl, slopes=True)
            assert angles.is_valid and slopes.is_valid, (circle, angles.fos,
                                                         slopes.fos)
            assert abs(slopes.fos / angles.fos - 1.0) < 0.05, (
                circle, angles.fos, slopes.fos)

    def test_a_dry_face_carries_no_water(self):
        p = _step()
        for circle, n in CIRCLES:
            _c, sl = _slices(p, circle, n)
            assert not [s.index for s in sl.slices
                        if s.water_force_h or s.pond_force_h
                        or s.water_weight], circle


class TestControl:
    def test_a_slope_without_a_face_is_sliced_as_before(self):
        p = _no_face()
        for circle, n in CIRCLES:
            _c, on = _slices(p, circle, n, dry=True)
            _c, off = _slices(p, circle, n, dry=False)
            assert ([s.to_dict() for s in on.slices]
                    == [s.to_dict() for s in off.slices]), circle


class TestTheSwitchMovesTheNumber:
    def test_off_the_face_is_back_inside_a_slice(self):
        """Rule 7, on the first circle: 79.38 deg and a straddled face."""
        p = _step()
        (circle, n) = CIRCLES[0]
        _c, sl = _slices(p, circle, n, dry=False)
        inside = [s for s in sl.slices
                  if s.base_x_left + 1e-9 < STEP_X < s.base_x_right - 1e-9]
        assert len(inside) == 1
        assert abs(_top_deg(inside[0]) - 79.38) < 0.01, _top_deg(inside[0])

    def test_off_corps_two_by_the_slopes_doubles(self):
        p = _step()
        (circle, n) = CIRCLES[0]
        c, sl_off = _slices(p, circle, n, dry=False)
        c, sl_on = _slices(p, circle, n, dry=True)
        off = _corps2(p, c, sl_off, slopes=True).fos
        on = _corps2(p, c, sl_on, slopes=True).fos
        assert off > 2.0 * on, (on, off)
