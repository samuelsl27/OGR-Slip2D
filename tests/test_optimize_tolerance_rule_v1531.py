# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.531 (D261, second half) — the Optimize Surfaces tolerance is refused by
the core's rule, ``ogr_core.project.rules.optimize_tolerance_refusal``
(OGR-Core 0.2.16, pinned by this version), at every door.

THE DEFECT
    0.1.527 stopped the walk at a fixed point and gave the API a bound of
    its own for ``search.optimize_tolerance`` (``settings_schema._BOUNDS``,
    above 0). A ``.ogr`` written by hand or a script still reached
    ``check_analysis_settings`` with 0, a negative value, NaN or +inf (a
    tolerance every pass meets, so the walk stops after five passes whatever
    they found) and was computed without a word.

THE INVARIANT
    * ``check_analysis_settings`` refuses 0, -1, NaN and +inf with the
      core's code ``rule.optimize_tolerance_not_positive``, and says nothing
      with the default (1e-9) or any finite positive value — rule 7: the
      setting moves whether the run goes ahead;
    * so ``run_analysis`` refuses the run (``AnalysisNotConfigured``) and
      ``run_configured_optimization``, the menu's Optimize, too;
    * the API refuses the same four values: 0 and -1 with the core's
      sentence, the same one the analysis gives — one rule, not two; NaN
      and +inf earlier, in ``coerce_value``, which refuses any float that is
      not finite (since 0.1.194); and ``describe`` still shows the range;
    * the tolerance is no longer a bound of the API (``_BOUNDS``): a copy of
      the rule is how two doors end up saying different things.

    There is no external value: what is pinned is the identity between the
    doors and the core's rule.

COST
    No analysis runs: the refusals come before any search. Well under 1 s.
"""
from __future__ import annotations

import math

import pytest

from ogr_core.project.demo import build_demo_project

CODE = "rule.optimize_tolerance_not_positive"
BAD = (0.0, -1.0, math.nan, math.inf)


def _codes(problems):
    return [getattr(p, "code", "") for p in problems]


class TestTheAnalysisAsksTheRule:

    def test_bad_values_are_refused(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        for value in BAD:
            p = build_demo_project()
            p.settings.search.optimize_tolerance = value
            assert CODE in _codes(check_analysis_settings(p)), value

    def test_good_values_say_nothing(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        for value in (None, 1e-9, 1e-3, 5.0):
            p = build_demo_project()
            if value is not None:
                p.settings.search.optimize_tolerance = value
            assert CODE not in _codes(check_analysis_settings(p)), value

    def test_the_run_is_refused(self):
        from ogr_slip2d.analysis_runner import (AnalysisNotConfigured,
                                                run_analysis)
        p = build_demo_project()
        p.settings.search.optimize_tolerance = 0.0
        with pytest.raises(AnalysisNotConfigured):
            run_analysis(p)

    def test_the_menus_optimize_is_refused(self):
        from ogr_core.geometry import Polyline, Vertex
        from ogr_slip2d.analysis_runner import (AnalysisNotConfigured,
                                                run_configured_optimization)
        from ogr_slip2d.surface import SlipSurface
        p = build_demo_project()
        p.settings.search.optimize_tolerance = math.nan
        start = SlipSurface(polyline=Polyline([Vertex(10, 25),
                                               Vertex(35, 15)]))
        with pytest.raises(AnalysisNotConfigured):
            run_configured_optimization(p, "bishop_simplified", start)


class TestTheApiAsksTheSameRule:

    def test_bad_values_are_refused_with_the_core_sentence(self):
        from ogr_api.errors import InvalidArgument
        from ogr_api.settings_schema import apply_changes
        from ogr_slip2d.analysis_runner import check_analysis_settings
        for value in BAD:
            p = build_demo_project()
            # the runner's pytest.raises gives no ``value``: catch it here
            try:
                apply_changes(p, {"search.optimize_tolerance": value})
            except InvalidArgument as e:
                refused = str(e)
            else:
                raise AssertionError(f"the API took {value!r}")
            assert p.settings.search.optimize_tolerance == 1e-9
            if not math.isfinite(value):
                assert "must be finite" in refused, (value, refused)
                continue
            # the analysis's sentence for the same value, word for word
            q = build_demo_project()
            q.settings.search.optimize_tolerance = value
            said = [s for s in check_analysis_settings(q)
                    if getattr(s, "code", "") == CODE]
            assert said and str(said[0]) in refused, (value, refused)

    def test_it_is_not_a_bound_of_the_api(self):
        from ogr_api import settings_schema as S
        assert "search.optimize_tolerance" not in S._BOUNDS
        assert "search.optimize_tolerance" not in S._STRICT_LOWER

    def test_the_range_is_still_described(self):
        from ogr_api.settings_schema import describe
        d = describe(build_demo_project(), "search")
        entry = d["search"]["optimize_tolerance"]
        assert entry["range"] == "positive and finite"
