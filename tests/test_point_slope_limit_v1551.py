# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D484 (v0.1.551): a Slope Limits window of zero width is a POINT where a Path
Search surface may daylight, not a window to drop.

The invariant
-------------
The Path Search clips each window to the ground before generating. Until
v0.1.550 it kept only windows wider than 1e-9, so [a, a] vanished: the start
range became the other window and nothing came out valid. On bank problem 62
(the reference's [0, 0] at the toe and [75, 150]) that was 0 of 39 983. Now a
window is dropped only when it misses the ground. A point window that is the
one nearest the toe is the start range, so every trial surface starts at x = a
exactly.

The reference (rule 1)
----------------------
Membership, as the reference documents the Slope Limits: an end daylights
inside a window. For [a, a] that means x = a. So every valid surface of the
run has one end at a (to the rounding of the ground crossing), the other end
in the other window, and there are valid surfaces at all. A window of
positive width clips exactly as before: ``max(lo', min(hi, x_right))`` is
``min(hi, x_right)`` whenever the width is positive.

Demo slope (``build_demo_project``): toe vertex at (35, 15), crest at
(25, 25), crest plateau from x = 0.
"""
from __future__ import annotations

_TOE = 35.0
_N = 120


def _path_run(left, right, left_2=0.0, right_2=20.0):
    from ogr_core.project.demo import build_demo_project
    from ogr_slip2d.analysis_runner import build_search
    p = build_demo_project()
    s = p.settings.search
    s.search_method = "path"
    s.surface_type = "non_circular"
    s.path_num_surfaces = _N
    s.slope_limit_left, s.slope_limit_right = left, right
    s.slope_limit_left_2, s.slope_limit_right_2 = left_2, right_2
    p.settings.advanced.parallel_search = False
    return build_search(p, "bishop_simplified").run(p)


_CACHE: dict = {}


def _point_run():
    if "point" not in _CACHE:
        _CACHE["point"] = _path_run(_TOE, _TOE)
    return _CACHE["point"]


class TestPointWindow:

    def test_the_point_window_gives_valid_surfaces(self):
        r = _point_run()
        assert r.valid_count > 0, (r.valid_count, r.invalid_count, r.notes)
        assert r.critical is not None and r.critical.is_valid

    def test_every_valid_surface_daylights_at_the_point(self):
        r = _point_run()
        valid = [e for e in r.all_evaluations() if e.is_valid]
        assert valid
        for e in valid:
            x0, x1 = e.surface.x_range()
            lo, hi = min(x0, x1), max(x0, x1)
            assert abs(hi - _TOE) <= 1e-9 * 50.0, (lo, hi)
            assert -1e-9 <= lo <= 20.0 + 1e-9, (lo, hi)

    def test_a_window_off_the_ground_is_still_dropped(self):
        # [80, 80] lies beyond the ground (x <= 50): no start range near the
        # toe is left but the crest window, and nothing starts at x = 80
        r = _path_run(80.0, 80.0)
        for e in r.all_evaluations():
            x0, x1 = e.surface.x_range()
            assert max(x0, x1) <= 50.0 + 1e-9
