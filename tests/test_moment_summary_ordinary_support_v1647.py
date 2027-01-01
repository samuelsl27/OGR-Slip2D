# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The two moments of the Ordinary method with a support on a polyline (D571).

INVARIANT. The moments ``moment_summary`` reads back are the ones the method
took: Ordinary balances ``N' + u*l``, the normal of the soil alone, and of a
support its part along the base, while the normal it PUBLISHES carries the
support's normal part T_N too (v0.1.216, D197). Ordinary does not iterate, so
the quotient of the two is its factor to rounding, with nothing a tolerance
could hide. T_N used to enter twice, at two different points, and the summary
answered that the forces do not give back the factor.

External: a polyline sampled from a circle tends to the circle, whose base
normals have no arm and whose moments are ``R`` times the sums of Fellenius
(1936), a road of ``moment_summary`` that reads neither N nor T_N.
"""
from __future__ import annotations

import math

from test_moment_summary_v1624 import (_circle, _kinds, _polyline, _project,
                                       _solve)

ORDINARY = "ordinary_fellenius"


def _summary(res, project):
    from ogr_slip2d.moment_summary import moment_summary
    return moment_summary(res, project)


def _normal_part(res) -> float:
    """The largest support force across a base, in kN/m."""
    return max(abs(-f[0] * math.sin(s.base_angle)
                   + f[1] * math.cos(s.base_angle))
               for s, f in zip(res.slices, res.details["support_force"]) if f)


class TestTheQuotientIsTheFactor:
    def test_active_passive_and_bare(self):
        from ogr_core.support import ForceOrientation as O
        act, pas = _kinds()
        cases = {"bare": {}, "bare, wet": {"water": True}}
        for name, kind in (("active", act), ("passive", pas)):
            for o in (O.TANGENT_TO_SLIP, O.HORIZONTAL):
                cases[f"{name} {o.name}"] = dict(application=kind,
                                                 orientation=o)
            cases[f"{name}, wet, kh"] = dict(
                application=kind, orientation=O.HORIZONTAL, water=True,
                kh=0.1)
        across = 0.0
        for name, kw in cases.items():
            p = _project(**kw)
            res = _solve(ORDINARY, p, _polyline(p))
            m = _summary(res, p)
            assert m.reason == "", (name, m)
            assert abs(m.resisting / m.driving / res.fos - 1.0) < 1e-9, (
                name, m, res.fos)
            if kw.get("application"):
                across = max(across, _normal_part(res))
        assert across > 5.0, across     # guard: a T_N that could count twice

    def test_the_other_methods_do_not_move(self):
        """Bishop, Spencer and GLE take the support's normal part at its own
        point, and their normals with it: they closed, and close."""
        act, pas = _kinds()
        from ogr_core.support import ForceOrientation as O
        for kind in (act, pas):
            p = _project(application=kind, orientation=O.HORIZONTAL)
            for mid in ("bishop_simplified", "spencer",
                        "gle_morgenstern_price"):
                assert _summary(_solve(mid, p, _polyline(p)),
                                p).reason == "", (mid, kind)


    def test_a_wall_that_acts_away_from_its_cut(self):
        """Its resultant leaves a couple, which Ordinary balances too."""
        from test_efp_wall_v1122 import _wall_project
        for kind in _kinds():
            p = _wall_project("centroid", application=kind)
            res = _solve(ORDINARY, p, _polyline(p))
            assert abs(res.details["support_summary"]["couple"]) > 1.0
            m = _summary(res, p)
            assert m.reason == "", (kind, m)
            assert abs(m.resisting / m.driving / res.fos - 1.0) < 1e-9, (
                kind, m, res.fos)


class TestThePolylineTendsToTheCircle:
    def test_a_support_across_the_base(self):
        """A force whose normal part is the large one: the moments of the
        sampled polylines approach those of the circle as the sample is
        refined, the error falling with it."""
        from ogr_core.geometry import Polyline, Vertex
        from ogr_core.support import ForceOrientation as O
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipSurface
        p = _project(application=_kinds()[0], orientation=O.HORIZONTAL)
        circle = _circle()
        # the same axis: a pair of moments is about a point
        p.settings.search.axis_x = circle.centre_x
        p.settings.search.axis_y = circle.centre_y
        want = _summary(_solve(ORDINARY, p, circle, n=200), p)
        sl = slice_surface(p, circle, num_slices=200).slices
        pts = [(sl[0].base_x_left, sl[0].base_y_left)]
        pts += [(s.base_x_right, s.base_y_right) for s in sl]
        errors = []
        for step in (40, 20, 10):
            picked = pts[::step]
            surf = SlipSurface(polyline=Polyline(
                vertices=[Vertex(*q) for q in picked]))
            m = _summary(_solve(ORDINARY, p, surf, n=200), p)
            assert m.reason == "", (step, m)
            errors.append(max(abs(m.resisting / want.resisting - 1.0),
                              abs(m.driving / want.driving - 1.0)))
        assert errors[0] > errors[1] > errors[2], errors
        assert errors[2] < 0.02, errors
