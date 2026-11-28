# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.529 (D264) — the Monte Carlo walk of *Optimize Surfaces* moves the two
end points of the surface by default, each sliding along the ground.

THE DEFECT
    ``OptimizeSettings.move_endpoints`` was False with no source: "keeping
    them fixed preserves the entry and exit found by the search". The walk's
    family moves them along the ground (Greco 1988, p. 1221: "m = 2n-2 are
    the free variables" for n vertices, the two ends on y = f(x); Greco
    2003; Husein Malkawi, Hassan and Sarma 2001, eq. 7 and figs. 3-4). It
    was not a project setting either, so no window, agent or bank run could
    free them. On the bank's 98 non-circular rows (``_auditoria/P5_D264``,
    0.1.526) freeing them takes the rows within 0.5 % of the published
    factor from 21 to 35, and problem 109 from +53 % to +0.19 %.

THE INVARIANT
    * verification problem 15 (Arai and Tagyo 1985, example 2: a weak layer
      between two strong ones), Janbu simplified, walked from the bank's
      archived critical surface with the bank's seed: within 0.5 % of the
      published 0.396 (rule 1, an external value), the toe end moved along
      the slope face and both ends on the ground;
    * with the switch ``ENDPOINTS_SLIDE_ON_GROUND`` off the same walk is the
      walk of 0.1.528, +1.6 % (rule 7: the switch moves the number);
    * an explicit ``move_endpoints`` wins over the switch, both ways, and
      ``from_dict`` keeps "not said" as None instead of reading it as
      fixed ends.

COST
    Three walks of about 4 s each on the 30-slice model: over the 5 s of a
    test because the value checked is the published one (rule 1).
"""
import math
from dataclasses import replace

#: verification problem 15, Janbu simplified, the published factor
_PUBLISHED = 0.396
#: the bank's seed (``_tools/ejecutar_no_circular.SEMILLA``)
_SEED = 20260819
#: the bank's archived critical surface of the Path Search, Janbu
#: simplified (``resultados_no_circular.json``, written by 0.1.234)
_START = [(19.1548, 15.7698), (25.1207, 15.1314), (31.0866, 14.4929),
          (36.9556, 15.74), (42.7072, 17.4486), (47.3171, 21.289),
          (51.4726, 25.617), (55.6281, 29.945), (59.7837, 34.273),
          (60.4817, 35.0)]


def _problem_15():
    """Figure 15.1 and table 15.1, as the bank's ``construir_modelo.py``
    builds them, with its Path Search model."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    p = Project("verification 15")
    ext = Polyline(vertices=[
        Vertex(0, 3), Vertex(96, 3), Vertex(96, 35), Vertex(72, 35),
        Vertex(48, 35), Vertex(24, 19), Vertex(18, 15), Vertex(0, 15)],
        closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(24, 19), Vertex(72, 35)], closed=False),
        btype=BoundaryType.MATERIAL))
    p.add_boundary(Boundary(polyline=Polyline(vertices=[
        Vertex(0, 3), Vertex(96, 35)], closed=False),
        btype=BoundaryType.MATERIAL))
    upper = Material(name="Upper", unit_weight=18.82,
                     strength=MohrCoulomb(cohesion=29.4, friction_angle=12.0))
    middle = Material(name="Middle", unit_weight=18.82,
                      strength=MohrCoulomb(cohesion=9.8, friction_angle=5.0))
    lower = Material(name="Lower", unit_weight=18.82,
                     strength=MohrCoulomb(cohesion=294.0, friction_angle=40.0))
    p.materials = [upper, middle, lower]
    p.resolve_regions()
    p.assign_material_at(50.0, 33.0, upper.id)
    p.assign_material_at(10.0, 12.0, middle.id)
    p.assign_material_at(50.0, 10.0, lower.id)
    p.settings.methods.num_slices = 30
    p.settings.methods.tolerance = 1e-4
    s = p.settings.search
    s.search_method, s.surface_type = "path", "non_circular"
    return p


_P15: dict = {}


def _walk(**kw):
    """The bank's walk on problem 15 from its archived critical surface."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.analysis_runner import build_search
    from ogr_slip2d.optimize import OptimizeSettings, optimize_surface
    from ogr_slip2d.surface import SlipSurface, snap_polyline_ends

    if "p" not in _P15:
        _P15["p"] = _problem_15()
    p = _P15["p"]
    start = SlipSurface(polyline=Polyline(
        vertices=[Vertex(x, y) for x, y in _START], closed=False))
    snap_polyline_ends(p, start)
    surface, res, rep = optimize_surface(
        p, build_search(p, "janbu_simplified"), start,
        OptimizeSettings(seed=_SEED, **kw))
    return surface, res, rep


_NEW: dict = {}


def _free_by_default():
    if "r" not in _NEW:
        _NEW["r"] = _walk()
    return _NEW["r"]


class TestProblem15:

    def test_free_ends_reach_the_published_factor(self):
        _s, res, _rep = _free_by_default()
        assert abs(res.fos / _PUBLISHED - 1.0) <= 0.005, res.fos

    def test_the_toe_end_slid_along_the_face(self):
        surface, _res, _rep = _free_by_default()
        (x0, y0) = (surface.polyline.vertices[0].x,
                    surface.polyline.vertices[0].y)
        (x1, y1) = (surface.polyline.vertices[-1].x,
                    surface.polyline.vertices[-1].y)
        assert abs(x0 - _START[0][0]) > 0.5        # it moved (D245: 19.1 -> ~18)
        # on the face (18, 15)-(24, 19), slope 2/3, or the toe flat at 15
        on_face = 18.0 <= x0 <= 24.0 and math.isclose(
            y0, 15.0 + (x0 - 18.0) * 2.0 / 3.0, abs_tol=1e-6)
        on_toe = x0 <= 18.0 and math.isclose(y0, 15.0, abs_tol=1e-6)
        assert on_face or on_toe, (x0, y0)
        assert math.isclose(y1, 35.0, abs_tol=1e-6), (x1, y1)

    def test_the_switch_off_is_the_old_walk(self):
        from ogr_slip2d import optimize as O
        saved = O.ENDPOINTS_SLIDE_ON_GROUND
        O.ENDPOINTS_SLIDE_ON_GROUND = False
        try:
            surface, res, _rep = _walk()
        finally:
            O.ENDPOINTS_SLIDE_ON_GROUND = saved
        assert res.fos / _PUBLISHED - 1.0 > 0.01, res.fos     # +1.6 %
        assert surface.polyline.vertices[0].x == _START[0][0] or math.isclose(
            surface.polyline.vertices[0].x, _START[0][0], abs_tol=1e-3)
        _s, free, _r = _free_by_default()
        assert res.fos > free.fos


class TestTheSettingSaysWho:

    def test_explicit_values_win_over_the_switch(self):
        from ogr_slip2d import optimize as O
        saved = O.ENDPOINTS_SLIDE_ON_GROUND
        try:
            for switch in (True, False):
                O.ENDPOINTS_SLIDE_ON_GROUND = switch
                assert O.ends_move(O.OptimizeSettings()) is switch
                assert O.ends_move(O.OptimizeSettings(
                    move_endpoints=True)) is True
                assert O.ends_move(O.OptimizeSettings(
                    move_endpoints=False)) is False
        finally:
            O.ENDPOINTS_SLIDE_ON_GROUND = saved

    def test_from_dict_keeps_not_said(self):
        from ogr_slip2d.optimize import OptimizeSettings
        o = OptimizeSettings()
        assert o.move_endpoints is None
        assert OptimizeSettings.from_dict(o.to_dict()).move_endpoints is None
        assert OptimizeSettings.from_dict({}).move_endpoints is None
        for v in (True, False):
            back = OptimizeSettings.from_dict(
                replace(o, move_endpoints=v).to_dict())
            assert back.move_endpoints is v
