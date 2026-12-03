# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.537 (D379) — with *Use checks for depth, elevation, concave surface*
off, what the walk of Optimize Surfaces refused reaches the notes of the run.

THE DEFECT
    With the checks off the walk evaluates against a SHALLOW COPY of the
    search (``_evaluator_for``), with the two Surface Filters cleared. The
    refusal counters of ``_RUN_COUNTERS`` are integers, so every ``+= 1`` of
    the walk stayed in the copy's ``__dict__``; ``BaseSearch.run`` writes its
    notes after the optimisation from the SEARCH's counters, which the walk
    never touched. Measured with 0.1.536 on the demo slope (Path Search,
    seed 10116, Optimize seed 13, ``step_fraction`` 0.5, ends free, 200
    iterations): the copy counted 5 bases above the ground, the run said
    nothing. On a direct walk of the demo slope, 277 in 4000 evaluations.
    It is the family of D255, which brought the same counters back from the
    grid's workers.

THE INVARIANT
    * what the copy counted during the walk is added to the search, as the
      difference over the walk, also when the walk is stopped: the run's
      ``bases_above_ground`` and its note ``search.base_above_ground`` speak
      of the walk as they do with the checks on (where the evaluator is the
      search itself);
    * nothing else moves: the factor of the walk and of the run is the one
      0.1.536 gave (checked against the 0.1.536 tree when this was written:
      1.1064375430805855 and 1.1055069034777623 with the checks off and on).
      The walk draws the same random numbers; the counters are only read.

    There is no external value for a count of refusals: what is pinned is
    the identity between what the walk counted and what the run reports.

COST
    Two Path Searches of 20 surfaces with a walk of 200 iterations, and one
    walk stopped after 150 evaluations. About 0.7 s.
"""
from dataclasses import replace

from ogr_core.project.demo import build_demo_project

import ogr_slip2d.optimize as O
from ogr_slip2d.search_note_messages import BASE_ABOVE_GROUND

_RUNS: dict = {}


def _search():
    from ogr_slip2d.methods.base import method_registry
    from ogr_slip2d.search import PathSearch
    s = PathSearch(method=method_registry()["bishop_simplified"](),
                   num_surfaces=20, num_slices=20, seed=10116)
    s.optimize_seed = 13
    return s


def _settings(checks):
    return O.OptimizeSettings(enabled=True, seed=1, step_fraction=0.5,
                              move_endpoints=True, use_surface_checks=checks,
                              max_iterations=200)


def _run(checks):
    """``(result, search, counted)``: the run, and what the walk's evaluator
    counted of bases above the ground (None when it is the search)."""
    if checks not in _RUNS:
        seen = []
        original = O._evaluator_for

        def spy(search, opts):
            e = original(search, opts)
            seen.append(e)
            return e

        p = build_demo_project()
        s = _search()
        s.optimize = _settings(checks)
        O._evaluator_for = spy
        try:
            r = s.run(p)
        finally:
            O._evaluator_for = original
        copies = [e for e in seen if e is not s]
        counted = (sum(e._base_above_ground for e in copies)
                   if copies else None)
        _RUNS[checks] = (r, s, counted)
    return _RUNS[checks]


def _codes(result):
    return [getattr(n, "code", None) for n in result.notes]


class TestTheWalksRefusalsReachTheRun:

    def test_with_the_checks_off_the_walk_refused_bases_above_ground(self):
        _r, _s, counted = _run(False)
        assert counted, "the walk refused nothing: the test proves nothing"

    def test_the_run_counts_what_the_copy_counted(self):
        r, s, counted = _run(False)
        assert s._base_above_ground == counted
        assert r.bases_above_ground == counted

    def test_and_says_it_in_its_notes(self):
        r, _s, _counted = _run(False)
        assert BASE_ABOVE_GROUND in _codes(r), _codes(r)

    def test_the_factors_are_those_of_0_1_536(self):
        # Rule 1 has no external value here; these are the factors the
        # 0.1.536 tree gave for the same runs, so the fix moved nothing.
        assert _run(False)[0].critical.fos == 1.1064375430805855
        assert _run(True)[0].critical.fos == 1.1055069034777623


class TestWithTheChecksOnNothingChanges:

    def test_the_evaluator_is_the_search(self):
        s = _search()
        assert O._evaluator_for(s, _settings(True)) is s

    def test_no_copy_was_made(self):
        _r, _s, counted = _run(True)
        assert counted is None


class TestAStoppedWalkStillHandsBack:

    def test_the_counts_up_to_the_stop(self):
        from ogr_core.geometry import Polyline, Vertex
        from ogr_slip2d.analysis_runner import build_evaluator
        from ogr_slip2d.surface import SlipSurface

        class Stop(Exception):
            pass

        def cb(done, _total):
            if done >= 150:
                raise Stop

        seen = []
        original = O._evaluator_for

        def spy(search, opts):
            e = original(search, opts)
            seen.append(e)
            return e

        p = build_demo_project()
        s = build_evaluator(p, "bishop_simplified")
        start = SlipSurface(polyline=Polyline(
            [Vertex(10, 25), Vertex(22, 14), Vertex(35, 15)]))
        opts = replace(_settings(False), max_iterations=4000)
        O._evaluator_for = spy
        try:
            try:
                O.optimize_surface(p, s, start, opts, progress_cb=cb)
            except Stop:
                pass
            else:
                raise AssertionError("the walk was not stopped")
        finally:
            O._evaluator_for = original
        (copy,) = seen
        assert copy is not s
        assert copy._base_above_ground > 0
        assert s._base_above_ground == copy._base_above_ground
