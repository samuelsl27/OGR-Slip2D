# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.580 -- a support that crosses the slip surface EXACTLY on a boundary
between two slices loads the slice whose column holds the bar on the sliding
mass's side of the crossing (defect D547).

THE INVARIANT (rule 1: an identity, not a captured number). The support's
force is a line load at the crossing, carried by the base of ONE slice. On a
boundary two bases share that point, and the factor of safety is
discontinuous there: a crossing a hair to the left of the boundary loads the
left slice, a hair to the right the right one. The bar delivers its force to
the mass through the length of it that lies inside the mass, so the factor
at the boundary is the LIMIT FROM THE MASS'S SIDE: equal, to the digit, to
the factor with the bar moved 1e-5 m so that it crosses inside the slice
whose column holds it, and different from the one with the bar moved the
other way. Two bars cross the same vertex of a kinked surface (a 14 deg base
meeting a 77 deg one, the shape of bank problem 111): one whose end inside
the mass lies to the LEFT of the crossing, one whose end lies to the RIGHT.

WHY THE MASS'S SIDE AND NOT THE REFERENCE'S CHOICE: the reference decides by
round-off -- the left slice on bank 030, the right one on bank 111, the same
configuration -- and with the right slice on 111 the methods stop agreeing
(Bishop 2.744, Spencer 2.036, corrected Janbu 3.335, Corps #1 1.601) where
with the left one they agree within 4 %. The measurement and the reasoning
are in ``support_integration.SUPPORT_TIE_TO_MASS_SIDE``.

CONTROL (rule 7): with the switch off, the bar whose mass end lies to the
right goes back to the slice on the left, and the factor moves.

The fixture is the slope of ``test_support_normal_v1137`` with a polyline
surface, 30 slices; three methods, so the rule is the lookup's and not one
method's. Each case is a handful of single-surface evaluations (well under a
second).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

#: The kinked surface: exit on the face at (31.75, 3), a 14 deg base up to
#: the vertex (40, 3), a 77 deg one up to the crest at (42, 12).
VERTEX = (40.0, 3.0)
EPS = 1e-5
NSLICES = 30
CAPACITY = 100.0


def _surface():
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=Polyline([
        Vertex(31.75, 3.0), Vertex(36.0, 2.0), Vertex(*VERTEX),
        Vertex(42.0, 12.0)]))


def _bar(head, tail):
    from ogr_core.geometry import Vertex
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  SupportInstance)
    return SupportInstance(
        type_id="soil_nail", head=Vertex(*head), tail=Vertex(*tail),
        force_application=ForceApplication.ACTIVE,
        orientation=ForceOrientation.TANGENT_TO_SLIP)


def _mass_end_left(d=0.0):
    """Horizontal, through the vertex; its head (inside the mass) on the
    left. ``d`` lifts it: down crosses the 14 deg base, up the 77 deg one."""
    return _bar((34.0, VERTEX[1] + d), (50.0, VERTEX[1] + d))


def _mass_end_right(d=0.0):
    """Steep, through the vertex; its head (inside the mass) on the right.
    ``d`` shifts it: left crosses the 14 deg base, right the 77 deg one."""
    return _bar((41.0 + d, 8.0), (39.0 + d, -2.0))


def _fos(method_cls, support):
    from test_support_normal_v1137 import _project
    from ogr_slip2d.slicer import slice_surface
    p = _project(support, capacity=CAPACITY)
    surf = _surface()
    sl = slice_surface(p, surf, num_slices=NSLICES)
    res = method_cls().compute_fos(p, surf, sl)
    assert res.fos is not None, res.error_message
    return res.fos


def _methods():
    from ogr_slip2d.methods.bishop import BishopSimplified
    from ogr_slip2d.methods.ordinary import OrdinaryFellenius
    from ogr_slip2d.methods.spencer import Spencer
    return (BishopSimplified, OrdinaryFellenius, Spencer)


class _Switch:
    """``SUPPORT_TIE_TO_MASS_SIDE`` set and PUT BACK (the runner runs no
    teardown)."""

    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import support_integration as si
        self.old = si.SUPPORT_TIE_TO_MASS_SIDE
        si.SUPPORT_TIE_TO_MASS_SIDE = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d import support_integration as si
        si.SUPPORT_TIE_TO_MASS_SIDE = self.old
        return False


class TestTheFixtureReallyHasATie:

    def test_the_slicer_puts_a_boundary_on_the_vertex(self):
        from test_support_normal_v1137 import _project
        from ogr_slip2d.slicer import slice_surface
        sl = slice_surface(_project(), _surface(), num_slices=NSLICES)
        assert any(abs(s.base_x_right - VERTEX[0]) < 1e-9
                   for s in sl.slices[:-1])

    def test_the_two_sides_give_different_factors(self):
        """Without a discontinuity there is nothing to decide, and the cases
        below would pass on any rule."""
        for cls in _methods():
            lo = _fos(cls, _mass_end_left(-EPS))
            hi = _fos(cls, _mass_end_left(+EPS))
            assert abs(hi - lo) / lo > 0.02, (cls.__name__, lo, hi)


class TestTheTieIsTheLimitFromTheMassSide:

    def test_mass_end_on_the_left_loads_the_left_slice(self):
        for cls in _methods():
            tie = _fos(cls, _mass_end_left())
            mass_side = _fos(cls, _mass_end_left(-EPS))
            other = _fos(cls, _mass_end_left(+EPS))
            assert abs(tie - mass_side) < 1e-6 * mass_side, (
                cls.__name__, tie, mass_side)
            assert abs(tie - other) > 0.02 * other, (cls.__name__, tie, other)

    def test_mass_end_on_the_right_loads_the_right_slice(self):
        for cls in _methods():
            tie = _fos(cls, _mass_end_right())
            mass_side = _fos(cls, _mass_end_right(+EPS))
            other = _fos(cls, _mass_end_right(-EPS))
            assert abs(tie - mass_side) < 1e-6 * mass_side, (
                cls.__name__, tie, mass_side)
            assert abs(tie - other) > 0.02 * other, (cls.__name__, tie, other)


class TestTheSwitchMovesTheNumber:

    def test_switched_off_the_right_bar_goes_back_to_the_left_slice(self):
        for cls in _methods():
            with _Switch(False):
                old = _fos(cls, _mass_end_right())
            new = _fos(cls, _mass_end_right())
            left = _fos(cls, _mass_end_right(-EPS))
            assert abs(old - left) < 1e-6 * left, (cls.__name__, old, left)
            assert abs(new - old) > 0.02 * old, (cls.__name__, new, old)

    def test_switched_off_the_left_bar_does_not_move(self):
        """Until v0.1.579 a tie always went left; a bar whose mass end lies
        on the left -- both cases of the bank -- reads what it read."""
        for cls in _methods():
            with _Switch(False):
                old = _fos(cls, _mass_end_left())
            assert old == _fos(cls, _mass_end_left()), cls.__name__
