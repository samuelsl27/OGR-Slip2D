# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The factor of safety against λ (spec 012, RF-7).

INVARIANT. The two curves are those of the method itself, and what they have
to fulfil is known without running them:

* they meet at the λ the method published, at the factor it published
  (Fredlund and Krahn 1977);
* at λ = 0 there is no inter-slice shear, so the factor by moments is
  Bishop's (1955) and the factor by forces is Janbu's simplified (1973),
  which other solvers of this program compute;
* with φ = 0 the resistance does not depend on the normal force, so on a
  circle the factor by moments is the same for every λ.

A curve that would not be of the surface is not given: a method without λ, a
surface without a solution, a model edited after the run.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

#: The iteration stops within the project's tolerance; the drawdown case is
#: of the order of 1.4 and lands within 7e-4.
_TOL = 1e-3


def _solve(project, mid, surface):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.slicer import slice_surface
    return build_method(project, mid).compute_fos(
        project, surface, slice_surface(project, surface, num_slices=25))


def _case(mid, **kw):
    from test_moment_summary_v1624 import _circle, _project
    from ogr_slip2d.lambda_curve import lambda_curve
    p, s = _project(**kw), _circle()
    if kw.get("mirror"):
        s.centre_x = 80.0 - s.centre_x
    r = _solve(p, mid, s)
    return p, s, r, lambda_curve(p, r)


def _at(curve, lam):
    i = curve.lambdas.index(lam)
    return curve.moment[i], curve.force[i]


class TestTheCurveIsTheMethods:
    CASES = ({}, dict(water=True, kh=0.1), dict(friction=0.0),
             dict(mirror=True))

    def test_the_branches_meet_at_the_published_lambda_and_factor(self):
        from ogr_slip2d.lambda_curve import METHODS
        for mid in METHODS:
            for kw in self.CASES:
                _p, _s, r, c = _case(mid, **kw)
                assert c.crosses, (mid, kw)
                assert c.lambda_star == r.details["lambda"], (mid, kw)
                assert abs(c.fos - r.fos) < 1e-9, (mid, kw)
                moment, force = _at(c, c.lambda_star)
                assert abs(moment - r.fos) < _TOL, (mid, kw, moment, r.fos)
                assert abs(force - r.fos) < _TOL, (mid, kw, force, r.fos)

    def test_they_are_on_opposite_sides_before_and_after(self):
        """A crossing, and not two curves that touch."""
        _p, _s, _r, c = _case("spencer")
        assert c.moment[0] > c.force[0]
        assert c.moment[-1] < c.force[-1]

    def test_without_interslice_shear_they_are_bishop_and_janbu(self):
        for kw in self.CASES:
            p, s, _r, c = _case("gle_morgenstern_price", **kw)
            moment, force = _at(c, 0.0)
            bishop = _solve(p, "bishop_simplified", s).fos
            janbu = _solve(p, "janbu_simplified", s).fos
            assert abs(moment - bishop) < _TOL, (kw, moment, bishop)
            assert abs(force - janbu) < _TOL, (kw, force, janbu)

    def test_without_friction_moments_do_not_see_lambda(self):
        _p, _s, _r, c = _case("spencer", friction=0.0)
        assert max(c.moment) - min(c.moment) < 1e-9
        assert max(c.force) - min(c.force) > 1e-3

    def test_a_drawdown_gives_the_curve_of_its_last_stage(self):
        from test_drawdown_usace_v169 import _appendix_g, _circle
        from ogr_slip2d.lambda_curve import lambda_curve
        p, s = _appendix_g(procedure="duncan_wright"), _circle()
        r = _solve(p, "spencer", s)
        c = lambda_curve(p, r)
        moment, force = _at(c, r.details["lambda"])
        assert abs(moment - r.fos) < _TOL and abs(force - r.fos) < _TOL

    def test_a_design_standard_is_applied_as_the_run_applied_it(self):
        from test_moment_summary_v1624 import _circle, _project
        from ogr_core.project import prepare_analysis_project
        from ogr_slip2d.lambda_curve import lambda_curve
        p = _project()
        plain = _solve(p, "spencer", _circle()).fos
        ds = p.settings.design_standard
        ds.enabled = True
        ds.apply_preset("eurocode7_da1c2")
        factored, _rep = prepare_analysis_project(p)
        r = _solve(factored, "spencer", _circle())
        c = lambda_curve(p, r)
        assert abs(c.fos - r.fos) < 1e-9 and r.fos < 0.9 * plain
        # the user's model is as it was
        assert abs(_solve(p, "spencer", _circle()).fos - plain) < 1e-12

    def test_the_slices_of_the_run_are_not_written_on(self):
        from ogr_slip2d.lambda_curve import lambda_curve
        p, _s, r, _c = _case("spencer")

        def numbers():
            return [{k: repr(v) for k, v in vars(sl).items()
                     if isinstance(v, (int, float, bool, type(None)))}
                    for sl in r.slices]
        before = numbers()
        assert len(before[0]) > 5
        lambda_curve(p, r)
        assert numbers() == before


class TestWithoutACurveItSaysWhy:
    def test_a_method_without_lambda(self):
        from ogr_slip2d.lambda_curve import NOT_A_LAMBDA_METHOD
        assert _case("bishop_simplified")[3] == NOT_A_LAMBDA_METHOD

    def test_a_surface_without_a_solution(self):
        import dataclasses
        from ogr_slip2d.lambda_curve import NO_SURFACE, lambda_curve
        p, _s, r, _c = _case("spencer")
        assert lambda_curve(p, dataclasses.replace(
            r, fos=None, converged=False,
            error_message="none")) == NO_SURFACE

    def test_a_model_that_is_no_longer_the_runs(self):
        from ogr_slip2d.lambda_curve import NOT_REPRODUCED, lambda_curve
        p, _s, r, _c = _case("spencer")
        p.seismic.enabled, p.seismic.kh = True, 0.1
        # the slices of the run do not have that force
        assert lambda_curve(p, r) == NOT_REPRODUCED
