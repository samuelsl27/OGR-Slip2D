# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The resisting and driving moments a surface's data tip shows (spec 012, RF-10).

INVARIANT. ``moment_summary`` gives the two moments the method's factor of
safety is the ratio of, or says why there is no such pair:

* with phi = 0 on a circle both are closed forms, ``R*sum(c*l)`` and
  ``sum(W*(x - x_c))``, written here from the slice geometry alone (the
  friction circle of Taylor 1937 with no friction). An ACTIVE support of
  capacity T along the surface takes ``R*T`` off the driving moment, and a
  PASSIVE one adds it to the resisting one (Duncan & Wright 2005, methods A
  and B);
* on any surface, with friction, water and an earthquake, their quotient is
  the factor the method published;
* a method that writes no moment equation has no pair, and says so;
* a result whose forces do not give back its factor is refused, never shown.
"""
from __future__ import annotations

import math

CREST_Y = 12.0
COHESION = 30.0
CAPACITY = 20.0
MOMENT = ("ordinary_fellenius", "bishop_simplified", "spencer",
          "gle_morgenstern_price")


def _circle():
    from ogr_slip2d.surface import SlipCircle
    return SlipCircle(centre_x=38.0, centre_y=26.0, radius=20.0)


def _project(friction=20.0, cohesion=8.0, application=None, kh=0.0,
             orientation=None, water=False, mirror=False):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.support import (ForceOrientation, SupportInstance,
                                  UserDefined)

    def at(x, y):
        return Vertex(80.0 - x if mirror else x, y)

    ext = Polyline(vertices=[at(0, -10), at(60, -10), at(60, CREST_Y),
                             at(50, CREST_Y), at(30, 0), at(0, 0)],
                   closed=True)
    ext.ensure_ccw()
    p = Project("moments")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=18.0,
                            strength=MohrCoulomb(cohesion=cohesion,
                                                 friction_angle=friction))]
    if water:
        from ogr_core.materials.material import PorePressureType
        p.materials[0].pore_pressure = PorePressureType.RU_COEFFICIENT
        p.materials[0].ru = 0.25
    if application is not None:
        p.support_types = [UserDefined(out_of_plane_spacing=1.0,
                                       points=[(0.0, CAPACITY)])]
        p.supports = [SupportInstance(
            type_id="user_defined", head=at(43.5, 8.0), tail=at(54.0, 8.0),
            force_application=application,
            orientation=orientation or ForceOrientation.TANGENT_TO_SLIP)]
    if kh:
        p.seismic.enabled = True
        p.seismic.kh = kh
    return p


def _polyline(project):
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface
    sl = slice_surface(project, _circle(), num_slices=30).slices
    pts = [(sl[0].base_x_left, sl[0].base_y_left)]
    pts += [(s.base_x_right, s.base_y_right) for s in sl]
    return SlipSurface(polyline=Polyline(vertices=[
        Vertex(*pts[i]) for i in (0, 6, 12, 18, 24, len(pts) - 1)]))


def _solve(method_id, project, surface, n=40):
    from ogr_slip2d.methods.base import method_registry
    from ogr_slip2d.slicer import slice_surface
    sl = slice_surface(project, surface, num_slices=n)
    return method_registry()[method_id]().compute_fos(project, surface, sl)


def _kinds():
    from ogr_core.support import ForceApplication as A
    return A.ACTIVE, A.PASSIVE


class TestClosedForm:
    """phi = 0, a circle: both moments written from the geometry alone."""

    def _forms(self):
        from ogr_slip2d.slicer import slice_surface
        c = _circle()
        sl = slice_surface(_project(0.0, COHESION), c, num_slices=40).slices
        return (c.radius * math.fsum(COHESION * s.base_length for s in sl),
                math.fsum(s.weight * (s.x_centre - c.centre_x) for s in sl))

    def test_the_two_moments_without_a_support(self):
        from ogr_slip2d.moment_summary import moment_summary
        r, d = self._forms()
        for mid in MOMENT:
            m = moment_summary(_solve(mid, _project(0.0, COHESION),
                                      _circle()))
            assert m.reason == "", (mid, m)
            assert abs(m.resisting / r - 1.0) < 1e-9, (mid, m, r)
            assert abs(m.driving / d - 1.0) < 1e-9, (mid, m, d)
            assert m.active_support is None

    def test_active_comes_off_the_driving_moment(self):
        from ogr_slip2d.moment_summary import moment_summary
        r, d = self._forms()
        t = CAPACITY * _circle().radius
        p = _project(0.0, COHESION, application=_kinds()[0])
        for mid in ("ordinary_fellenius", "bishop_simplified"):
            m = moment_summary(_solve(mid, p, _circle()))
            assert abs(m.resisting / r - 1.0) < 1e-9, (mid, m)
            assert abs(m.driving / (d - t) - 1.0) < 1e-9, (mid, m)
            assert abs(m.active_support / -t - 1.0) < 1e-9, (mid, m)

    def test_passive_joins_the_resisting_moment(self):
        from ogr_slip2d.moment_summary import moment_summary
        r, d = self._forms()
        t = CAPACITY * _circle().radius
        p = _project(0.0, COHESION, application=_kinds()[1])
        for mid in ("ordinary_fellenius", "bishop_simplified"):
            m = moment_summary(_solve(mid, p, _circle()))
            assert abs(m.resisting / (r + t) - 1.0) < 1e-9, (mid, m)
            assert abs(m.driving / d - 1.0) < 1e-9, (mid, m)
            assert m.active_support is None


class TestTheQuotientIsTheFactor:
    def test_every_moment_method_on_both_kinds_of_surface(self):
        from ogr_core.support import ForceOrientation
        from ogr_slip2d.moment_summary import moment_summary
        act, pas = _kinds()
        flat = ForceOrientation.HORIZONTAL
        cases = {"dry": {}, "ru": {"water": True}, "kh": {"kh": 0.1},
                 "mirrored": {"mirror": True, "kh": 0.1},
                 "active": {"application": act},
                 "passive": {"application": pas},
                 "active, horizontal": {"application": act,
                                        "orientation": flat},
                 "passive, horizontal": {"application": pas,
                                         "orientation": flat}}
        bad = []
        for name, kw in cases.items():
            p = _project(**kw)
            circle = _circle()
            surfaces = {"circle": circle}
            if kw.get("mirror"):
                from ogr_slip2d.surface import SlipCircle
                surfaces = {"circle": SlipCircle(
                    centre_x=42.0, centre_y=26.0, radius=20.0)}
            else:
                surfaces["polyline"] = _polyline(p)
            for kind, surf in surfaces.items():
                for mid in MOMENT:
                    res = _solve(mid, p, surf)
                    m = moment_summary(res, p)
                    if m.reason:
                        bad.append((name, kind, mid, res.fos, res.converged,
                                    m.reason))
                    elif not (m.resisting > 0 and m.driving > 0):
                        bad.append((name, kind, mid, m))
        assert not bad, "\n".join(map(str, bad))


class TestWhatHasNoPair:
    def test_a_method_without_a_moment_equation_says_so(self):
        from ogr_slip2d.moment_summary import (NO_MOMENT_EQUATION,
                                               moment_summary)
        for mid in ("janbu_simplified", "corps_engineers_2",
                    "lowe_karafiath"):
            m = moment_summary(_solve(mid, _project(), _circle()))
            assert (m.reason, m.resisting, m.driving) == (
                NO_MOMENT_EQUATION, None, None), (mid, m)

    def test_forces_that_do_not_close_are_refused(self):
        from ogr_slip2d.moment_summary import DOES_NOT_CLOSE, moment_summary
        res = _solve("bishop_simplified", _project(), _circle())
        res.fos *= 1.05
        m = moment_summary(res)
        assert m.reason == DOES_NOT_CLOSE and m.resisting is None

    def test_a_result_without_forces_is_refused(self):
        from ogr_slip2d.moment_summary import NOT_PUBLISHED, moment_summary
        res = _solve("bishop_simplified", _project(), _circle())
        res.base_shear_strength = []
        assert moment_summary(res).reason == NOT_PUBLISHED


class TestTheSupportsOfTheSurface:
    def test_the_summary_names_each_support_that_crosses(self):
        act, _ = _kinds()
        p = _project(application=act)
        for mid in MOMENT + ("janbu_simplified", "corps_engineers_1"):
            s = _solve(mid, p, _circle()).details["support_summary"]
            (sid, force, active), = s["forces"]
            assert (sid, active) == (p.supports[0].id, True), mid
            assert abs(force - CAPACITY) < 1e-9, mid

    def test_without_supports_the_details_are_the_old_ones(self):
        res = _solve("bishop_simplified", _project(), _circle())
        assert "support_summary" not in res.details
