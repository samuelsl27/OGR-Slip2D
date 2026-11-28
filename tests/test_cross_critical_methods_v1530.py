# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.530 (D258) — at the end of a run with several methods, each method takes
the lowest of its own critical surface and the other methods' critical
surfaces evaluated with it.

THE DEFECT
    ``run_analysis`` ran one search per method and left each method with the
    critical surface of ITS search. The reference documents the cross as the
    reason a result changes when a method is added or removed: at the end of
    the computation it takes the global minimum surfaces of all methods,
    computes them with the other methods, and a method whose factor is lower
    on another's surface reports that surface. With Optimize Surfaces each
    method walks its own critical surface somewhere else, so one method's
    optimised surface can be better for another (the bank's census,
    ``_auditoria/D258_cruce``: 14 to 16 of some 85 non-circular rows).

THE INVARIANT
    * on the demo slope (Path Search of 10 surfaces, Optimize Surfaces of
      50 evaluations; Bishop, Janbu simplified and Spencer) Janbu takes
      Bishop's optimised surface and Spencer Janbu's; with the cross
      switched off neither does (rule 7: the switch moves the number). The
      case is the one that also fails on 0.1.526, with its fixed ends
      (Janbu 1.10896 there, 1.10178 on Bishop's surface): with 20 surfaces
      and 100 evaluations 0.1.526 crossed nothing;
    * the identity the reference describes: the factor Janbu publishes IS
      the factor ``evaluate_surfaces`` gives for Bishop's critical surface
      with Janbu, and for every pair of methods the published minimum is
      not above the other method's critical surface evaluated with it;
    * the run says it (``method.crossed_critical``), the result names its
      source (``crossed_from``), the agent's summary too, and the
      population identity of D377 holds (``attempts`` counts the surface);
    * a circular grid cannot move: every method evaluates the same circles,
      so the cross finds nothing (and nothing is added).

COST
    Two runs of under 0.5 s, a dozen single-surface evaluations and a small
    circular grid. About 3 s.
"""
import math

_METHODS = ["bishop_simplified", "janbu_simplified", "spencer"]


def _path_model():
    from ogr_core.project.demo import build_demo_project
    p = build_demo_project()
    s = p.settings.search
    s.surface_type, s.search_method, s.path_num_surfaces = (
        "non_circular", "path", 10)
    s.optimize_enabled = True
    s.optimize_max_iterations = 50
    p.settings.methods.enabled_methods = list(_METHODS)
    return p


_RUNS: dict = {}


def _run(cross):
    if cross not in _RUNS:
        from ogr_slip2d import analysis_runner as AR
        saved = AR.CROSS_METHOD_CRITICALS
        AR.CROSS_METHOD_CRITICALS = cross
        try:
            p = _path_model()
            _RUNS[cross] = (p, AR.run_analysis(p))
        finally:
            AR.CROSS_METHOD_CRITICALS = saved
    return _RUNS[cross]


def _with(p, surface, mid):
    from ogr_slip2d.analysis_runner import evaluate_surfaces
    r = evaluate_surfaces(p, surface, [mid]).results[mid]
    return None if r is None or not r.is_valid else r.fos


class TestTheCross:

    def test_janbu_takes_bishops_surface(self):
        _p, off = _run(False)
        _p, on = _run(True)
        j_off = off.results["janbu_simplified"]
        j_on = on.results["janbu_simplified"]
        assert all(r.crossed is None for r in off.results.values())
        assert j_on.crossed_from == "bishop_simplified"
        assert j_on.critical is j_on.crossed
        assert j_on.critical.fos < j_off.critical.fos
        assert on.results["spencer"].crossed_from == "janbu_simplified"
        assert on.results["bishop_simplified"].crossed is None

    def test_the_published_factor_is_the_other_surface_evaluated(self):
        p, on = _run(True)
        j = on.results["janbu_simplified"]
        bishop_surface = on.results["bishop_simplified"].critical.surface
        assert math.isclose(_with(p, bishop_surface, "janbu_simplified"),
                            j.critical.fos, rel_tol=0, abs_tol=1e-12)

    def test_no_method_is_above_another_critical_surface(self):
        p, off = _run(False)
        _p, on = _run(True)
        for m in _METHODS:
            for k in _METHODS:
                if k == m:
                    continue
                f = _with(p, off.results[k].critical.surface, m)
                if f is not None:
                    assert on.results[m].critical.fos <= f + 1e-12, (m, k)

    def test_it_is_said_and_counted(self):
        import ogr_slip2d.method_note_messages as MN
        from ogr_api.results import search_summary
        _p, off = _run(False)
        _p, on = _run(True)
        text = MN.method_note_text(
            MN.CROSSED_CRITICAL, source="bishop_simplified", factor=0.0,
            own=0.0).split(":")[0]
        assert any(text in str(w) for w in on.warnings)
        assert not any(text in str(w) for w in off.warnings)
        j_on = on.results["janbu_simplified"]
        j_off = off.results["janbu_simplified"]
        assert j_on.attempts == j_off.attempts + 1
        assert j_on.valid_count == j_off.valid_count + 1
        assert any(r is j_on.crossed for r in j_on.steered)
        s = search_summary("janbu_simplified", j_on)
        assert s["crossed_from"] == "bishop_simplified"
        assert "crossed_from" not in search_summary(
            "bishop_simplified", on.results["bishop_simplified"])


class TestWithoutASeedThePopulationsDiffer:
    """Found by the review of v0.1.530: with Random Numbers = random each
    method draws its own Path population, so the other method's critical
    surface is new to it and has to be crossed (``_already_seen``)."""

    def test_no_method_is_above_another_critical_surface(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_project()
        s = p.settings.search
        s.surface_type, s.search_method, s.path_num_surfaces = (
            "non_circular", "path", 10)
        s.optimize_enabled = False
        p.settings.statistics.seed = None
        p.settings.random_numbers.method = "random"
        assert p.settings.analysis_seed() is None
        p.settings.methods.enabled_methods = list(_METHODS)
        out = run_analysis(p)
        for m in _METHODS:
            for k in _METHODS:
                if k == m:
                    continue
                f = _with(p, out.results[k].critical.surface, m)
                if f is not None:
                    assert out.results[m].critical.fos <= f + 1e-12, (m, k)


class TestACircularGridCannotMove:

    def test_nothing_crosses_on_a_grid(self):
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.analysis_runner import run_analysis
        p = build_demo_project()
        s = p.settings.search
        s.surface_type, s.search_method = "circular", "grid"
        s.grid_nx = s.grid_ny = 4
        p.settings.methods.enabled_methods = ["bishop_simplified",
                                              "spencer"]
        out = run_analysis(p)
        for r in out.results.values():
            assert r.crossed is None and r.crossed_from is None
