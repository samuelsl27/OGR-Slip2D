# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.527 (D261) — the Monte Carlo walk of Optimize Surfaces ends even when
nothing it draws can be evaluated, and the API refuses a Tolerance the walk
could never meet.

THE DEFECT
    Only an evaluation spends an iteration of ``_walk``. A trial that
    ``_moved`` cannot place or ``_admissible`` turns away is skipped for
    free, and once the step is at its floor the only way out is
    ``_converged``, which asks ``abs(...) < tolerance``: never true with a
    Tolerance of 0, below 0 or NaN. On the demo slope, the flat start
    (10, 25)-(35, 15) with the concave box unticked (a ceiling of 0°) has
    every trial rejected before evaluation: densified to 12 points it is a
    straight line, and moving any vertex kinks it upwards somewhere. With a
    Tolerance of 0 the loop never ended (killed by ``timeout`` in 0.1.485 and
    0.1.526). ``settings_schema._BOUNDS`` bounded ``methods.tolerance`` but
    not ``search.optimize_tolerance``, so the agent and scripts got there.

THE INVARIANT
    * the flat start with Tolerance 0, -1 or NaN comes back with 0
      iterations and the start itself, in both modes (one vertex at a time
      and *Explore All Vertices*). ``_converged`` is wrapped by a counter
      that raises after 20 000 calls, so the tree of 0.1.526 FAILS here
      instead of hanging the suite;
    * the cut acts only where nothing was evaluated: with the ceiling at 5°
      the same start walks 4000 iterations, and the result is identical, bit
      for bit, with the cut disabled (``_STALL_PASSES`` set to infinity, an
      A/B in the same process) — factor, iterations, passes, accepted and
      rejected, in both modes;
    * rule 7 at the API: ``apply_changes`` refuses 0, -1 and NaN for
      ``search.optimize_tolerance`` and accepts 1e-9, the dialog's floor.

    There is no external value for a walk that does not move: what is
    pinned is the identity (the start returned unchanged) and the A/B.

COST
    The flat walks evaluate only the start; the two 4000-iteration walks of
    the control run twice each. About 3 s.
"""
import math
from dataclasses import replace

import pytest

from ogr_core.geometry import Polyline, Vertex
from ogr_core.project.demo import build_demo_project


def _flat():
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=Polyline([Vertex(10, 25), Vertex(35, 15)]))


def _walk(tolerance, ceiling, explore):
    from ogr_slip2d.analysis_runner import build_evaluator
    from ogr_slip2d.optimize import optimize_surface, settings_from_project

    p = build_demo_project()
    # fixed ends: the flat start rejects every trial only while its ends
    # stay put (since v0.1.529, D264, a free end slides along the ground
    # and some of those trials are evaluated)
    opts = replace(settings_from_project(p.settings), seed=1,
                   tolerance=tolerance, max_concave_angle_deg=ceiling,
                   explore_all_vertices=explore, move_endpoints=False)
    return optimize_surface(p, build_evaluator(p, "bishop_simplified"),
                            _flat(), opts)


class _Hung(Exception):
    pass


def _guarded(fn):
    """Run ``fn`` with ``_converged`` counted: a walk that asks it 20 000
    times is the walk that never ends, and fails here instead."""
    from ogr_slip2d import optimize as O

    real = O._converged
    calls = [0]

    def counted(history, tolerance):
        calls[0] += 1
        if calls[0] > 20_000:
            raise _Hung("the walk did not end")
        return real(history, tolerance)

    O._converged = counted
    try:
        return fn()
    finally:
        O._converged = real


class TestTheWalkEnds:

    def _ends(self, tolerance, explore):
        surface, res, rep = _guarded(lambda: _walk(tolerance, 0.0, explore))
        assert rep.iterations == 0
        assert res is not None and res.is_valid
        assert rep.final_fos == rep.initial_fos == res.fos
        # the start itself, densified as the walk densifies it
        pts = [(v.x, v.y) for v in surface.polyline.vertices]
        assert pts[0] == (10.0, 25.0) and pts[-1] == (35.0, 15.0)
        for (x, y) in pts:
            assert math.isclose(y, 25.0 - 10.0 * (x - 10.0) / 25.0,
                                abs_tol=1e-9)

    def test_tolerance_zero(self):
        self._ends(0.0, False)

    def test_tolerance_zero_exploring_all_vertices(self):
        self._ends(0.0, True)

    def test_tolerance_negative_and_nan(self):
        for tol in (-1.0, math.nan):
            for explore in (False, True):
                self._ends(tol, explore)


class TestTheCutMovesNothingThatWasEvaluated:

    def _same(self, explore):
        from ogr_slip2d import optimize as O

        def run():
            _s, res, rep = _walk(0.0, 5.0, explore)
            return (res.fos, rep.iterations, rep.passes, rep.accepted,
                    rep.rejected)

        new = run()
        saved = O._STALL_PASSES
        O._STALL_PASSES = math.inf
        try:
            old = run()
        finally:
            O._STALL_PASSES = saved
        assert new == old
        assert new[1] == 4000          # stopped by Maximum Iterations
        assert new[0] < 1.66           # and it did walk (start 1.66756)

    def test_one_vertex_at_a_time(self):
        self._same(False)

    def test_exploring_all_vertices(self):
        self._same(True)


class TestTheApiRefusesATolerance:

    def test_refused(self):
        from ogr_api.errors import InvalidArgument
        from ogr_api.settings_schema import apply_changes
        p = build_demo_project()
        for value in (0, -1, math.nan):
            with pytest.raises(InvalidArgument):
                apply_changes(p, {"search.optimize_tolerance": value})
            assert p.settings.search.optimize_tolerance > 0

    def test_the_dialog_floor_is_accepted(self):
        from ogr_api.settings_schema import apply_changes
        p = build_demo_project()
        apply_changes(p, {"search.optimize_tolerance": 1e-9})
        assert p.settings.search.optimize_tolerance == 1e-9
