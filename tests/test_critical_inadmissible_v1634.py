# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D492 (v0.1.634): the project says whether an inadmissible surface may be the
critical one, ``settings.advanced.critical_includes_inadmissible`` (OGR-Core
0.2.39), and the program applies it.

The invariants
--------------
1. Off, the default, nothing moves: the critical surface is the lowest
   admissible one. On, it is the lowest of all the valid ones.
2. The setting chooses, it does not search: on a grid the two runs evaluate
   the same circles, so what one publishes the other holds.
   ``critical(on) == critical_any(off)`` and
   ``admissible_critical(on) == critical(off)``, bit for bit.
3. The checks still say what they said (``admissible``), and the run says
   that what it published is inadmissible, with the admissible one.
4. Whoever follows the critical surface follows the setting: ``top_n``, the
   statistics, the sensitivity (the same predicate) and the back analysis.
   Optimize Surfaces does not: its walk accepts admissible surfaces only.

The references (rule 1)
-----------------------
The identities of invariant 2. And, on the reference program's critical
Spencer circle of verification problem 59 (slope 5), the mass its results
file reports, x from 0 to 12.583: with the thrust test of v0.1.558
(``HELD_BY_SUPPORT`` off) that mass is inadmissible, the setting off
publishes another mass of the circle and the setting on the reference's.

Cost: two grids of 63 circles, two block searches, a few circles and one
window, about 8 s.
"""
from __future__ import annotations

import copy
from types import SimpleNamespace

import test_block4_v1202 as block4
import test_support_held_faces_v1559 as held

_MID = "spencer"
_RUNS: dict = {}


class _old_thrust_test:
    """The admissibility of v0.1.558, which rejects the reference's mass."""

    def __enter__(self):
        from ogr_slip2d import support_integration as si
        self.kept, si.HELD_BY_SUPPORT = si.HELD_BY_SUPPORT, False

    def __exit__(self, *_exc):
        from ogr_slip2d import support_integration as si
        si.HELD_BY_SUPPORT = self.kept


def _project(on, user_circle=False):
    p = held._model()
    s = p.settings
    s.methods.enabled_methods = [_MID]
    s.methods.num_slices = 30
    s.advanced.critical_includes_inadmissible = on
    q = s.search
    q.grid_x_min, q.grid_x_max = -31.5, -29.5
    q.grid_y_min, q.grid_y_max = 30.5, 32.5
    q.grid_nx = q.grid_ny = 2
    q.radius_increment = 6
    if user_circle:
        p.user_surfaces = [held._circle()]
    return p


def _run(on):
    """The two runs, computed once and only read."""
    if on not in _RUNS:
        from ogr_slip2d.analysis_runner import run_analysis
        with _old_thrust_test():
            _RUNS[on] = run_analysis(_project(on), allow_unconfigured=True)
    return _RUNS[on]


def _circle(on):
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.search import GridSearch, as_published
    with _old_thrust_test():
        return as_published(GridSearch(
            method=method_registry()[_MID](), num_slices=30, min_area=0.0,
            critical_includes_inadmissible=on).evaluate_circle(
                held._model(), held._circle()), on)


def _codes(warnings):
    out = []
    for w in warnings:
        args = getattr(w, "args", None) or {}
        inner = args.get("note") if isinstance(args, dict) else None
        out.append((inner or {}).get("code") or getattr(w, "code", ""))
    return out


# ======================================================================
class TestTheMassOfTheReference:

    def test_on_the_circle_answers_for_the_mass_the_reference_reports(self):
        off, on = _circle(False), _circle(True)
        ends = [(r.slices.slices[0].base_x_left,
                 r.slices.slices[-1].base_x_right) for r in (off, on)]
        assert off.admissible and ends[0][1] < 1e-6, ends
        assert not on.admissible
        assert abs(ends[1][0]) < 1e-6 and abs(ends[1][1] - 12.583185) < 1e-3

    def test_each_mass_keeps_the_other(self):
        off, on = _circle(False), _circle(True)
        assert off.lower_inadmissible.fos == on.fos < off.fos
        assert on.passed_over_admissible.fos == off.fos
        assert getattr(on, "lower_inadmissible", None) is None


# ======================================================================
class TestTheRunPublishesWhatTheProjectSays:

    def test_it_moves_the_number(self):
        off, on = (_run(k).results[_MID] for k in (False, True))
        assert off.critical.admissible and not on.critical.admissible
        assert on.critical.fos < 0.8 * off.critical.fos, (
            on.critical.fos, off.critical.fos)

    def test_it_chooses_and_does_not_search(self):
        off, on = (_run(k).results[_MID] for k in (False, True))
        assert on.critical.fos == off.critical_any.fos
        assert on.admissible_critical.fos == off.critical.fos
        assert off.admissible_critical is off.critical
        assert (on.attempts, on.valid_count, on.invalid_count) == (
            off.attempts, off.valid_count, off.invalid_count)

    def test_the_first_of_the_list_is_the_critical_one(self):
        for k in (False, True):
            sr = _run(k).results[_MID]
            assert sr.top_n(1)[0] is sr.critical
        on = _run(True).results[_MID]
        factors = [r.fos for r in on.top_n(100)]
        assert factors == sorted(factors)

    def test_each_run_says_what_it_left_aside(self):
        from ogr_slip2d import method_note_messages as MN
        off, on = _run(False), _run(True)
        assert _codes(off.warnings).count(MN.LOWER_INADMISSIBLE) == 1
        assert MN.PUBLISHED_INADMISSIBLE not in _codes(off.warnings)
        assert _codes(on.warnings).count(MN.PUBLISHED_INADMISSIBLE) == 1
        assert MN.LOWER_INADMISSIBLE not in _codes(on.warnings)
        said = next(str(w) for w in on.warnings
                    if "published" in str(w) and "inadmissible" in str(w))
        sr = on.results[_MID]
        assert "%.4f" % sr.critical.fos in said
        assert "%.4f" % sr.admissible_critical.fos in said

    def test_it_says_it_in_spanish_with_its_reason(self):
        from ogr_gui.core_messages import note_line, note_text
        from ogr_gui.i18n import current_language, set_language
        kept = current_language()
        note = next(w for w in _run(True).warnings
                    if "critical surface published" in str(w))
        try:
            set_language("es")
            said = note_line(note)
            reason = note_text(_run(True).results[_MID].critical.admissibility_note)
        finally:
            set_language(kept)
        assert "La superficie crítica publicada (" in said, said
        assert "Motivo del rechazo: " in said and "{" not in said
        assert "the " not in said.split("Motivo del rechazo: ")[1], said
        assert reason is not None

    def test_nothing_is_said_of_an_admissible_critical(self):
        from ogr_slip2d.analysis_runner import published_inadmissible_note
        from ogr_slip2d.search import SearchResult
        r = held._spencer(held._model())
        assert r.admissible
        assert published_inadmissible_note(SearchResult(
            method_id=_MID, evaluations=[r], includes_inadmissible=True)) == []

    def test_the_agent_reads_both(self):
        from ogr_api.results import search_summary
        off, on = (search_summary(_MID, _run(k).results[_MID])
                   for k in (False, True))
        assert "critical_admissible" not in off and "lowest_inadmissible" in off
        assert "lowest_inadmissible" not in on
        assert on["critical_admissible"]["fos"] == off["critical"]["fos"]
        assert on["critical"]["fos"] == off["lowest_inadmissible"]["fos"]


# ======================================================================
class TestTheUsersSurfaces:

    def _notes(self, on):
        """The notes on a hand-drawn circle whose only mass is rejected and
        which is not the critical surface."""
        from ogr_slip2d.search import SearchResult, GridSearch
        from ogr_slip2d.methods import method_registry
        project = held._model()
        project.user_surfaces = [held._circle()]
        rejected = copy.copy(_circle(True))
        lower = copy.copy(rejected)
        lower.fos, lower.admissible = 0.5 * rejected.fos, True
        search = GridSearch(method=method_registry()[_MID](), num_slices=30,
                            critical_includes_inadmissible=on)
        search._pending_notes = []
        search.evaluate_circle = lambda *_a, **_k: rejected
        result = SearchResult(method_id=_MID, evaluations=[lower],
                              includes_inadmissible=on)
        search._evaluate_user_surfaces(project, result)
        return [(n.code, str(n)) for n in search._pending_notes]

    def test_it_is_not_told_that_it_cannot_be_the_critical_one(self):
        from ogr_slip2d import search_note_messages as SN
        (off,), (on,) = self._notes(False), self._notes(True)
        assert off[0] == SN.USER_INADMISSIBLE and "cannot be" in off[1]
        assert on[0] == SN.USER_REJECTED and "cannot be" not in on[1]

    def test_nor_is_a_polyline(self):
        from ogr_slip2d import search_note_messages as SN
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch, SearchResult
        from ogr_slip2d.surface import UserPolylineSurface
        project = held._model()
        x0, _y0, x1, _y1 = project.bounding_box()
        line = UserPolylineSurface.from_points(
            [(x0 + f * (x1 - x0), 0.0) for f in (0.2, 0.5, 0.8)])

        def said(on):
            search = GridSearch(method=method_registry()[_MID](),
                                critical_includes_inadmissible=on)
            search._pending_notes = []
            search.evaluate_surface = lambda *_a, **_k: _circle(True)
            search._evaluate_user_polyline(
                project, SearchResult(method_id=_MID), line)
            return search._pending_notes[-1]
        off, on = said(False), said(True)
        assert off.code == SN.USER_PL_INADMISSIBLE
        assert on.code == SN.USER_PL_REJECTED and "cannot be" not in str(on)


# ======================================================================
class TestWhoFollowsTheCriticalSurface:

    def test_the_samples_of_the_statistics(self):
        """The case of v0.1.202: with the m-alpha check on, some samples of
        the circle are rejected and lost. The setting counts them, with the
        check still on, and the values are the ones it gives switched off."""
        from ogr_slip2d.probabilistic import run_global_minimum
        from ogr_core.statistics import SamplingMethod

        def values(**advanced):
            p, det, rv = block4._screen_case()
            for name, v in advanced.items():
                setattr(p.settings.advanced, name, v)
            m = run_global_minimum(
                p, det, [rv], num_samples=30, seed=11, num_slices=25,
                sampling=SamplingMethod.LATIN_HYPERCUBE
            ).by_method["bishop_simplified"]
            return m.failed_samples, list(m.statistics.values)
        lost, _kept = values()
        assert lost > 0
        every = values(critical_includes_inadmissible=True)
        assert every[0] == 0 and len(every[1]) == 30
        assert every == values(check_m_alpha=False)

    def test_the_points_of_the_sensitivity(self):
        from ogr_slip2d.sensitivity import run_sensitivity

        def points(on):
            p, det, rv = block4._screen_case()
            p.settings.advanced.critical_includes_inadmissible = on
            sweep, = run_sensitivity(
                p, det, [rv], intervals=6, num_slices=25
            ).by_method["bishop_simplified"].values()
            return len(sweep.values)
        assert points(True) == 7 > points(False)

    def test_the_overall_slope_and_its_surfaces(self):
        """A run whose only surface is rejected: a lost sample with the
        setting off; with it on, a sample of the run and of the surface."""
        from ogr_core.statistics import available_variables
        from ogr_slip2d.probabilistic import (_accumulate_surfaces,
                                              run_overall_slope)
        from ogr_slip2d.search import SearchResult
        p, det, rv = block4._screen_case()
        ev = copy.copy(det["bishop_simplified"])
        ev.admissible = False
        assert rv.key in [v.key for v in available_variables(p)]
        for on in (False, True):
            run = SearchResult(method_id="bishop_simplified",
                               evaluations=[ev], includes_inadmissible=on)
            m = run_overall_slope(
                p, lambda _mid: SimpleNamespace(run=lambda _p: run), [rv],
                ["bishop_simplified"], num_samples=6, seed=3
            ).by_method["bishop_simplified"]
            assert m.failed_samples == (0 if on else 6)
            per_surface = {}
            _accumulate_surfaces(run, per_surface)
            assert len(per_surface) == int(on)

    def test_an_optimised_surface_replaces_by_the_same_rule(self):
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch
        good = SimpleNamespace(admissible=True, fos=1.4, details={},
                               is_valid=True)
        low = SimpleNamespace(admissible=False, fos=1.1, details={},
                              is_valid=True)
        for on in (False, True):
            s = GridSearch(method=method_registry()[_MID](),
                           critical_includes_inadmissible=on)
            assert s._not_worse(low, good) is on
            assert s._not_worse(good, low) is not on

    def test_an_overall_slope_sample(self):
        from ogr_slip2d.probabilistic import counts_as_sample
        r = SimpleNamespace(is_valid=True, admissible=False, fos=1.2)
        assert not counts_as_sample(r) and counts_as_sample(r, True)
        r.is_valid = False
        assert not counts_as_sample(r, True)

    def test_the_back_analysis(self):
        """The surface that needs the most force is a rejected one: left
        out with the setting off, the one that governs with it on."""
        from ogr_slip2d import run_messages as RM
        from ogr_slip2d.back_analysis import run_back_analysis
        from ogr_slip2d.methods import get_method
        from ogr_slip2d.search import GridSearch
        from ogr_slip2d.surface import SlipCircle
        ws = block4._ws()
        p = ws.get(block4._slope(ws)).project
        gs = GridSearch(method=get_method("janbu_simplified")(),
                        num_slices=30, min_area=0.0)
        a, b = (gs.evaluate_circle(p, SlipCircle(
            centre_x=25.0, centre_y=35.0, radius=r)) for r in (27.0, 24.5))

        def back(evs, on):
            run = SimpleNamespace(evaluations=evs, includes_inadmissible=on)
            return run_back_analysis(
                p, SimpleNamespace(run=lambda _p: run, slice_store=None),
                1.5 * max(a.fos, b.fos), 12.0, "janbu_simplified")
        alone = [back([r], False).required_force for r in (a, b)]
        most, least = (a, b) if alone[0] > alone[1] else (b, a)
        rejected = copy.copy(most)
        rejected.admissible = False
        off, on = (back([rejected, least], k) for k in (False, True))
        assert off.required_force == min(alone)
        assert "inadmissible_governed" in off.notes
        assert on.required_force == max(alone) > off.required_force
        assert "inadmissible_governed" not in on.notes
        assert on.notes["inadmissible_governs"].code == (
            RM.BACK_GOVERNED_BY_INADMISSIBLE)

    def test_the_run_on_a_ky_objective_names_the_ky(self):
        from ogr_slip2d.analysis_runner import published_inadmissible_note
        from ogr_slip2d.search import SearchResult

        def surface(fos, ky, admissible):
            return SimpleNamespace(
                fos=fos, details={"ky": ky}, admissible=admissible,
                is_valid=True, admissibility_note="m_alpha")
        run = SearchResult(method_id=_MID, objective="ky", evaluations=[
            surface(1.1, 0.30, True), surface(1.4, 0.05, False)],
            includes_inadmissible=True)
        said, = published_inadmissible_note(run)
        assert "(Ky = 0.0500)" in said and "gives Ky = 0.3000" in said
        assert "1.4" not in said and "1.1" not in said


# ======================================================================
class TestTheSearchDoesNotSeeIt:
    """The setting is applied to a finished population: a guided search, its
    guards and the walk of Optimize work as with it off."""

    _DONE: dict = {}

    @classmethod
    def _block(cls, on):
        """The demo slope whose Block Search finds impossible factors, with
        Optimize Surfaces after it."""
        if on not in cls._DONE:
            from ogr_api import call
            ws = block4._ws()
            pid = block4._slope(ws, soil={"model": "mohr_coulomb", "params": {
                "cohesion": 3.0, "friction_angle": 35.0}}, water=True)
            q = ws.get(pid).project.settings
            q.methods.enabled_methods = ["bishop_simplified"]
            q.methods.num_slices = 25
            q.search.search_method = "block"
            q.search.surface_type = "non_circular"
            for name in ("num_surfaces", "block_num_surfaces"):
                if hasattr(q.search, name):
                    setattr(q.search, name, 150)
            q.advanced.critical_includes_inadmissible = on
            run = call(ws, "analysis_run", project_id=pid, wait_seconds=60)
            assert run["state"] == "done", run
            cls._DONE[on] = (ws, run["result_id"])
        ws, rid = cls._DONE[on]
        return ws, rid, ws.find_result(rid)[1].payload()["results"][
            "bishop_simplified"]

    def test_the_same_surfaces_and_another_critical(self):
        off, on = (self._block(k)[2] for k in (False, True))
        assert [r.fos for r in on.evaluations] == [
            r.fos for r in off.evaluations]
        assert on.critical.fos == off.critical_any.fos < off.critical.fos
        assert on.admissible_critical.fos == off.critical.fos

    def test_optimize_walks_from_the_admissible_one(self):
        from ogr_api import call
        out = {}
        for on in (False, True):
            ws, rid, _sr = self._block(on)
            got = call(ws, "optimize_run", result_id=rid,
                       max_iterations=120, wait_seconds=60)
            assert got["state"] == "done", got
            res = ws.find_result(got["result_id"])[1].payload()
            out[on] = res["results"]["bishop_simplified"]
        assert out[True].admissible
        assert out[True].fos == out[False].fos

    def test_the_window_walks_from_it_too(self):
        from ogr_slip2d.optimize import walk_from
        off, on = (self._block(k)[2] for k in (False, True))
        assert walk_from(off) is off.critical
        assert walk_from(on).admissible and walk_from(on) is not on.critical
        only = SimpleNamespace(critical=SimpleNamespace(admissible=False),
                               includes_inadmissible=True,
                               admissible_critical=None)
        assert walk_from(only) is only.critical

    def test_the_masses_change_places_once_the_walk_is_over(self):
        """The circle of problem 59: whatever asks the search for it before
        gets the admissible mass, and the population the other one."""
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch, SearchResult
        search = GridSearch(method=method_registry()[_MID](), num_slices=30,
                            min_area=0.0, critical_includes_inadmissible=True)
        with _old_thrust_test():
            r = search.evaluate_circle(held._model(), held._circle())
        assert r.admissible and not r.lower_inadmissible.admissible
        low = r.lower_inadmissible
        run = SearchResult(method_id=_MID, evaluations=[r], minima=[r],
                           steered=[r], optimized=r)
        search._publish(run)
        assert run.includes_inadmissible
        for held_by in (run.evaluations, run.minima, run.steered,
                        [run.optimized]):
            assert held_by[0] is low
        assert run.critical is low and run.admissible_critical is r

    @staticmethod
    def _search(on, method=_MID):
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch
        return GridSearch(method=method_registry()[method](), num_slices=30,
                          min_area=0.0, critical_includes_inadmissible=on)

    def test_a_surface_the_user_drew(self):
        """The circle of problem 59, drawn: evaluated after the choice is
        made, so its own door has to make it."""
        from ogr_slip2d.search import SearchResult
        from ogr_slip2d.surface import UserPolylineSurface
        project = held._model()
        project.user_surfaces = [held._circle()]
        x0, _y0, x1, _y1 = project.bounding_box()
        line = UserPolylineSurface.from_points(
            [(x0 + f * (x1 - x0), 0.0) for f in (0.2, 0.5, 0.8)])
        for on in (False, True):
            want = _circle(on)
            search = self._search(on)
            search._pending_notes = []
            run = SearchResult(method_id=_MID, includes_inadmissible=on)
            with _old_thrust_test():
                search._evaluate_user_surfaces(project, run)
                # the polyline's door, handed the two masses of that circle
                search.evaluate_surface = lambda p, _s: (
                    search.evaluate_circle(p, held._circle()))
                search._evaluate_user_polyline(project, run, line)
            assert [(r.fos, r.admissible) for r in run.user_evaluations] == [
                (want.fos, want.admissible)] * 2

    def test_a_surface_evaluated_alone(self):
        """A sample of the statistics, and the agent's *surface_evaluate*."""
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        from ogr_slip2d.probabilistic import _evaluate_on
        for on in (False, True):
            want = _circle(on)
            with _old_thrust_test():
                assert _evaluate_on(held._model(), self._search(on),
                                    held._circle()).fos == want.fos
                p = _project(on)
                p.settings.search.min_area = 0.0
                p.settings.methods.tolerance = 1e-3     # the method's default
                got = evaluate_surfaces(p, held._circle(),
                                        allow_unconfigured=True).results[_MID]
            assert (got.fos, got.admissible) == (want.fos, want.admissible)

    def test_a_surface_handed_from_another_method(self):
        """Clipped by a weak layer it is handed as its base: a whole circle,
        with its two masses to choose from."""
        from ogr_slip2d.analysis_runner import _cross_method_criticals
        from ogr_slip2d.search import SearchResult
        from ogr_slip2d.surface import WeakLayerSurface
        other = "bishop_simplified"
        project = held._model()
        for on in (False, True):
            want = _circle(on)
            theirs, high = copy.copy(want), copy.copy(want)
            high.fos, high.admissible = 100.0, True
            theirs.surface = WeakLayerSurface(base=held._circle())
            results = {
                other: SearchResult(method_id=other, evaluations=[theirs],
                                    steered=[theirs]),
                _MID: SearchResult(method_id=_MID, evaluations=[high],
                                   includes_inadmissible=on)}
            with _old_thrust_test():
                _cross_method_criticals(
                    project, {m: self._search(on, m) for m in results},
                    results)
            assert results[_MID].crossed.fos == want.fos
            assert results[_MID].critical is results[_MID].crossed

    def test_optimize_surfaces_of_the_window(self):
        """It walks from the admissible one, and publishes the mass the
        setting says."""
        import test_f3b_ops_v1201 as f3b
        import test_optimize_wiring_v1104 as ow
        if f3b._qt() is None:
            return
        from PySide6.QtWidgets import QInputDialog

        import ogr_slip2d.analysis_runner as runner
        from ogr_gui.main_window import MainWindow
        p = ow._slope()
        mid = "bishop_simplified"
        sr = runner.build_search(p, mid).run(p)
        good = sr.critical
        low = copy.copy(good)
        low.surface = copy.deepcopy(good.surface)
        low.fos, low.admissible = 0.5 * good.fos, False
        sr.evaluations = list(sr.evaluations) + [low]
        sr.includes_inadmissible = True
        assert sr.critical is low
        walked, mass = [], copy.copy(low)
        real, raw = runner.run_configured_optimization, QInputDialog.getInt

        def optimise(project, method, surface, **kw):
            walked.append(surface)
            out = real(project, method, surface, **kw)
            out[1].lower_inadmissible = mass
            return out
        w = MainWindow()
        runner.run_configured_optimization = optimise
        QInputDialog.getInt = staticmethod(
            lambda *a, **k: (ow._MAX_ITERATIONS, True))
        try:
            w._attach_project(p)
            w.last_search_results = {mid: sr}
            w.last_search_result = sr
            w._optimize_surfaces()
            assert walked[0] is good.surface
            assert w.last_search_results[mid].optimized is mass
        finally:
            QInputDialog.getInt = raw
            runner.run_configured_optimization = real
            w.project.is_dirty = False
            w.close()
            w.deleteLater()

    def test_a_newmark_run_with_upslope_sliding(self):
        from ogr_slip2d.search import SearchResult
        far = SimpleNamespace(is_valid=True, admissible=False, fos=1.2,
                              details={"ky": 0.1,
                                       "newmark_displacement": 0.5})
        near = SimpleNamespace(is_valid=True, admissible=True, fos=1.1,
                               details={"ky": 0.1,
                                        "newmark_displacement": 0.2})
        for on in (False, True):
            run = SearchResult(method_id=_MID, objective="ky",
                               evaluations=[near, far], net_newmark=True,
                               includes_inadmissible=on)
            assert min(run.evaluations, key=run.rank_key) is (
                far if on else near)

    def test_the_optimised_faces_of_sarma_do_not_lose_it(self):
        """Under F the optimised faces replace the critical surface always,
        because an inadmissible factor was not one to keep: with the setting
        on it is, and the admissible faces give a higher one."""
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.sarma.angles import OPTIMIZED_GLOBAL
        from ogr_slip2d.sarma.wedges import Wedges
        from ogr_slip2d.search import GridSearch
        wedges = object.__new__(Wedges)
        wedges.vertical = object()
        old = SimpleNamespace(fos=1.7794, admissible=False, is_valid=True,
                              details={}, slices=wedges, surface=None)
        new = SimpleNamespace(fos=1.7901, admissible=True, is_valid=True,
                              details={})
        for on in (False, True):
            s = GridSearch(method=method_registry()[_MID](),
                           critical_includes_inadmissible=on)
            s._angles_mode = lambda: OPTIMIZED_GLOBAL
            s._angle_optimum = lambda *_a, **_k: object()
            s._optimised_result = lambda *_a, **_k: new
            assert s.optimized_angles_of(None, old) is (None if on else new)


# ======================================================================
class TestTheDoorsToIt:

    def test_every_search_takes_it(self):
        from ogr_slip2d.analysis_runner import build_evaluator, build_search
        for on in (False, True):
            p = _project(on)
            assert build_evaluator(
                p, _MID).critical_includes_inadmissible is on
            for name, kind in (
                    ("grid", "circular"), ("slope", "circular"),
                    ("auto_refine", "circular"), ("block", "non_circular"),
                    ("path", "non_circular"),
                    ("simulated_annealing", "non_circular"),
                    ("particle_swarm", "non_circular"),
                    ("auto_refine", "non_circular")):
                p.settings.search.search_method = name
                p.settings.search.surface_type = kind
                search = build_search(p, _MID)
                assert search.critical_includes_inadmissible is on, name

    def test_the_file_and_the_agent(self):
        from ogr_api.settings_schema import apply_changes
        from ogr_core.project import Project
        p = _project(False)
        key = "critical_includes_inadmissible"
        assert key not in p.to_dict()["settings"]["advanced"]
        apply_changes(p, {"advanced." + key: True})
        back = Project.from_dict(p.to_dict())
        assert back.settings.advanced.critical_includes_inadmissible is True

    def test_the_advanced_page_shows_and_writes_it(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from ogr_core.project.settings import ProjectSettings
        from ogr_gui.dialogs.project_settings_dialog import _AdvancedPage
        for was in (False, True):
            s = ProjectSettings()
            s.advanced.critical_includes_inadmissible = was
            page = _AdvancedPage(s)
            try:
                assert page.chk_any_critical.isChecked() is was
                page.apply()
                assert s.advanced.critical_includes_inadmissible is was
                page.chk_any_critical.setChecked(not was)
                page.apply()
                assert s.advanced.critical_includes_inadmissible is not was
            finally:
                page.deleteLater()
