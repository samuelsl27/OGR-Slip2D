# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.576 (D548) — with Slope Limits declared, the slope face the searches
read is one whose TOE lies within the span of the windows.

WHAT WAS WRONG

``failure_direction.steepest_face_index`` took the steepest ground segment
among those that overlap the span of the windows (D491). On bank problem 042,
a dam whose original declares two windows (99.7-143.2 on the crest and
204.3-265 at the right toe), the LEFT face (0, 0)-(110, 54) overlaps that span
by its top 10 m and is steeper (0.49 against 0.40), so it was the face. The
Path Search then took the crest window for the toe's, steered every path back
to the crest and stayed at 2.1485 against the reference's 1.877, with 300 or
3000 paths alike. With the right face it gives 1.9093 with 300 paths and
1.8864 (+0.5 %) with 3000.

THE RULE, AND ITS SOURCE

The searches that read the face start at its toe, and the reference starts
them within the window nearest the toe of the slope (help, Path Search: one
set halved, or of two sets the one closest to the toe). A face whose toe lies
outside every window is not the slope being searched. Measured on the whole
bank (``_auditoria/P11c/d548_censo_cara``, 539 models): the face moves on
three, all Path Searches with two windows.

INVARIANTS (rule 1: identities of the geometry, no measured number)

1. On the dam of 042 with its two windows the face is the right one; with
   the switch off the left one comes back (rule 7).
2. With one window over the whole ground, or with no limits, the face does
   not move.
3. A Path Search on that dam starts in the crest window and ends in the toe
   window (the window and the filter held that before too: this one is an
   invariant, not the discriminating test), and finds a lower factor than
   with the switch off, which is.

With the rule left out, the face test and the factor test fail.
"""
from __future__ import annotations

import contextlib

_GROUND = ((0.0, 0.0), (110.0, 54.0), (130.0, 54.0), (265.0, 0.0))
_WINDOWS = ((99.68, 143.23), (204.27, 265.0))


@contextlib.contextmanager
def _switch(on: bool):
    from ogr_slip2d import failure_direction as fd
    before = fd.FACE_TOE_IN_LIMITS
    fd.FACE_TOE_IN_LIMITS = on
    try:
        yield
    finally:
        fd.FACE_TOE_IN_LIMITS = before


def _top():
    from ogr_core.geometry import Vertex
    return [Vertex(x, y) for x, y in _GROUND]


def _face(limits):
    from ogr_core.project import Project
    from ogr_slip2d.failure_direction import slope_face
    return slope_face(_top(), Project("D548"), limits)


class TestTheFace:

    def test_two_windows_take_the_face_whose_toe_they_hold(self):
        assert _face(_WINDOWS) == (2, 3)
        with _switch(False):
            assert _face(_WINDOWS) == (0, 1)

    def test_one_window_over_the_ground_and_no_limits_do_not_move_it(self):
        for limits in (((0.0, 265.0),), None):
            on = _face(limits)
            with _switch(False):
                off = _face(limits)
            assert on == off == (0, 1), (limits, on, off)


_RUNS: dict = {}


def _dam():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection
    pts = [(0.0, -10.0), (265.0, -10.0), (265.0, 0.0), (130.0, 54.0),
           (110.0, 54.0), (0.0, 0.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D548 dam")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Fill", unit_weight=19.0,
                            strength=MohrCoulomb(cohesion=20.0,
                                                 friction_angle=25.0))]
    p.settings.units.failure_direction = FailureDirection.LEFT_TO_RIGHT
    s = p.settings.search
    s.search_method = "path"
    s.surface_type = "non_circular"
    s.path_num_surfaces = 200
    (s.slope_limit_left, s.slope_limit_right), (s.slope_limit_left_2,
                                                s.slope_limit_right_2) = _WINDOWS
    p.settings.advanced.parallel_search = False
    return p


def _run(on: bool):
    if on not in _RUNS:
        from ogr_slip2d.analysis_runner import run_analysis
        with _switch(on):
            p = _dam()
            r = run_analysis(p, ["bishop_simplified"], allow_unconfigured=True)
        _RUNS[on] = r.results["bishop_simplified"].critical
    return _RUNS[on]


class TestThePathSearch:

    def test_it_starts_on_the_crest_and_ends_at_the_toe(self):
        c = _run(True)
        v = c.surface.polyline.vertices
        xs = sorted((v[0].x, v[-1].x))
        assert _WINDOWS[0][0] - 1e-6 <= xs[0] <= _WINDOWS[0][1] + 1e-6, xs
        assert _WINDOWS[1][0] - 1e-6 <= xs[1] <= _WINDOWS[1][1] + 1e-6, xs

    def test_the_switch_moves_the_number(self):
        on, off = _run(True), _run(False)
        assert on.fos < off.fos * 0.97, (on.fos, off.fos)
