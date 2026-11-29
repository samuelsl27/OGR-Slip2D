# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.532 (D472) — a Monte Carlo walk of Optimize Surfaces that does not
evaluate a single trial says so, and why, at the three doors.

THE DEFECT
    ``_walk`` turns trials away for free before spending an evaluation on
    them: x not increasing, a concave bend above the ceiling, a free end off
    the ground. When every trial is turned away, the fixed-point cut of D261
    (0.1.527) ends the walk, and it came back with the start, 0 iterations
    and ``rep.notes`` empty. The search said nothing; the menu said "No
    improvement found" with a summary of 0 evaluations; the agent got a
    ``final_fos`` equal to the start. A reader takes that to mean the start
    was already optimal, when nothing had been compared with it. Measured on
    the demo slope, the flat start (10, 25)-(35, 15) with Bishop, seed 1,
    the ends fixed and the concave box unticked (a ceiling of 0°): 10
    passes, 0 iterations, no note.

THE INVARIANT
    * that walk carries ``rep.notes["no_trial_evaluated"]`` with the code
      ``search.opt.no_trial_evaluated``, the passes, and the trials turned
      away by rule, which add up to the trials drawn — in both modes (one
      vertex at a time and *Explore All Vertices*). The factor and the
      iterations are what they were: the start, 0;
    * rule 7, the note speaks only when it is true: with the ends free (the
      default since 0.1.529, D264) or the ceiling at 5° the same start is
      walked, and there is no note. Those two walks are the numbers the ficha
      measured with 0.1.530 (1.58079 in 750 iterations, 1.29122 in 1659):
      counting the rejections draws no random number, so the walks are the
      walks they were;
    * the search with Optimize Surfaces says it in ``res.notes``
      (``search.opt.walks_not_evaluated``, nesting the walk's note); the
      menu's notes panel and its status line carry it; the agent's summary
      (``optimize_summary``, what ``optimize_run`` answers) carries its code.

    There is no external value for a walk that does not move: what is
    pinned is the identity (the start returned, nothing evaluated) and the
    absence of the note wherever something was evaluated.

COST
    The flat walks evaluate only the start; the two control walks run 750 and
    1659 evaluations once each. About 3 s.
"""
import types
from dataclasses import replace

from ogr_core.geometry import Polyline, Vertex
from ogr_core.project.demo import build_demo_project


def _flat():
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=Polyline([Vertex(10, 25), Vertex(35, 15)]))


_WALKS: dict = {}


def _walk(ends, ceiling, explore=False):
    """One walk of the flat start, computed once per combination."""
    key = (ends, ceiling, explore)
    if key not in _WALKS:
        from ogr_slip2d.analysis_runner import build_evaluator
        from ogr_slip2d.optimize import optimize_surface, settings_from_project
        p = build_demo_project()
        opts = replace(settings_from_project(p.settings), seed=1,
                       max_concave_angle_deg=ceiling, move_endpoints=ends,
                       explore_all_vertices=explore)
        _WALKS[key] = optimize_surface(
            p, build_evaluator(p, "bishop_simplified"), _flat(), opts)
    return _WALKS[key]


def _code(note):
    return getattr(note, "code", None)


class TestTheWalkSaysIt:

    def test_fixed_ends_and_no_concave_bend_evaluate_nothing(self):
        from ogr_slip2d.optimize import NO_TRIAL_EVALUATED
        import ogr_slip2d.search_note_messages as SN
        for explore in (False, True):
            _s, _r, rep = _walk(False, 0.0, explore)
            assert rep.iterations == 0, explore
            assert rep.final_fos == rep.initial_fos, explore
            note = rep.notes[NO_TRIAL_EVALUATED]
            assert _code(note) == SN.OPT_NO_TRIAL_EVALUATED
            assert note.args["passes"] == rep.passes
            parts = note.args["parts"]
            # the ends are fixed and the start is straight: only the
            # concave rule can turn a trial away, and it is the unticked box
            assert [p["code"] for p in parts] == [SN.OPT_TURNED_CONCAVE_NONE]
            assert sum(p["args"]["n"] for p in parts) == note.args["drawn"]
            assert note.args["drawn"] > 0

    def test_a_walk_that_evaluates_says_nothing_new(self):
        from ogr_slip2d.optimize import NO_TRIAL_EVALUATED
        for ends, ceiling, fos, iterations in ((True, 0.0, 1.58079, 750),
                                               (False, 5.0, 1.29122, 1659)):
            _s, _r, rep = _walk(ends, ceiling)
            assert NO_TRIAL_EVALUATED not in rep.notes, (ends, ceiling)
            assert rep.iterations == iterations, (ends, ceiling)
            assert round(rep.final_fos, 5) == fos, (ends, ceiling)


class TestTheDoorsSayIt:

    def test_the_search(self):
        import ogr_slip2d.search_note_messages as SN
        from ogr_slip2d.analysis_runner import build_search
        for ends, expected in ((False, True), (True, False)):
            p = build_demo_project()
            s = p.settings.search
            s.surface_type, s.search_method = "non_circular", "path"
            s.optimize_enabled = True
            s.optimize_max_concave_angle_enabled = False
            search = build_search(p, "bishop_simplified")
            search.optimize = replace(search.optimize, move_endpoints=ends)
            # a critical surface far below anything the walk can return, so
            # the search keeps its own and only the note is in question
            crit = types.SimpleNamespace(surface=_flat(), is_valid=True,
                                         admissible=True, fos=0.01)
            result = types.SimpleNamespace(minima=None, critical=crit,
                                           evaluations=[crit], optimized=None)
            saved = getattr(search, "_pending_notes", None)
            search._pending_notes = []
            try:
                search._optimize_result(p, result)
                notes = list(search._pending_notes)
            finally:
                search._pending_notes = saved
            said = [n for n in notes
                    if _code(n) == SN.OPT_WALKS_NOT_EVALUATED]
            assert bool(said) is expected, ends
            if said:
                assert said[0].args["n"] == 1
                assert said[0].args["walked"] == 1
                assert (said[0].args["first"]["code"]
                        == SN.OPT_NO_TRIAL_EVALUATED)
            assert result.optimized is None

    def test_the_menu(self):
        from ogr_gui.main_window import (no_improvement_text,
                                         optimisation_task_notes)
        from ogr_slip2d.optimize import NO_TRIAL_EVALUATED
        _s, _r, silent = _walk(False, 0.0)
        note = silent.notes[NO_TRIAL_EVALUATED]
        assert optimisation_task_notes(silent, ["w"]) == ["w", note]
        assert str(note) in no_improvement_text(silent)
        _s, _r, walked = _walk(True, 0.0)
        assert optimisation_task_notes(walked) == []
        assert "did not evaluate" not in no_improvement_text(walked)

    def test_the_agent(self):
        # the summary of ``optimize_run`` gives every note of the report as
        # its sentence (``json_safe``: a coded note is a ``str``), as it
        # gives "snap"; the key says which note it is
        from ogr_api.results import optimize_summary
        from ogr_slip2d.optimize import NO_TRIAL_EVALUATED
        _s, res, rep = _walk(False, 0.0)
        out = optimize_summary(res, rep)
        assert out["final_fos"] == out["initial_fos"]
        assert (out["notes"][NO_TRIAL_EVALUATED]
                == str(rep.notes[NO_TRIAL_EVALUATED]))
        assert "did not evaluate a single surface" in out["notes"][
            NO_TRIAL_EVALUATED]
        _s, res, rep = _walk(True, 0.0)
        assert NO_TRIAL_EVALUATED not in optimize_summary(res, rep)["notes"]
