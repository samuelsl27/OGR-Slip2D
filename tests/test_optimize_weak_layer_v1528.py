# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.528 (D260) — *Optimize Surfaces* optimises a critical surface that a
weak layer has clipped, by walking its base, and says so when it cannot.

THE DEFECT
    A critical surface clipped onto a weak layer is a ``WeakLayerSurface``:
    a base read through the joints, with no ``polyline`` of its own.
    ``BaseSearch._surfaces_to_optimize`` kept only surfaces with a
    ``polyline``, so such a critical surface was dropped before the walk
    and ``_optimize_result`` returned without a note. On the planar joint
    of ``tests/test_weak_layer_v1121.py`` (Spencer, 40 slices, Path Search
    of 50 surfaces) the box ticked and unticked gave the same 1.393515,
    number for number (rule 7). The menu and the agent refused it with
    ``OPTIMISE_A_WEAK_LAYER``.

THE INVARIANT
    * with the box ticked the run's ``optimized`` result exists, is still a
      ``WeakLayerSurface`` (every step of the walk is clipped again), lies
      below the search's own 1.393515, and is the critical surface;
    * it IS the walk of the base: ``optimize_surface`` on
      ``critical.surface.base`` with the search's own settings and seed
      gives the same factor, to the last bit (the identity the fix rests
      on, measured without the fix as 1.365531 in 0.1.485);
    * unticked, ``optimized`` stays None: the box moves the number;
    * ``_as_optimisable`` (the several-minima path) takes a clipped surface
      by its base, a polyline as it is and a circle onto its arc;
    * a clipped surface whose base the walk cannot move is left out WITH
      a note, ``search.opt.weak_layer_not_walked``;
    * the door of the menu and the agent (``run_configured_optimization``,
      and ``optimize_run`` of the API through it)
      walks the base too, and no longer needs to be refused.

    There is no external value for the walked factor: what is pinned is
    that the walk happens and lowers the factor, and the identity with the
    walk of the base.

COST
    Two Path Searches of 50 surfaces, two walks of the base and one job of
    the agent in a subprocess. About 6 s.
"""
import types
from dataclasses import replace

from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
from ogr_core.materials import Material
from ogr_core.materials.builtin_models import MohrCoulomb
from ogr_core.project import Project

#: the search's own critical factor on this model, ticked or not, before the
#: fix (D260, measured with 0.1.485 and again with 0.1.527)
#: v0.1.562 (D536) -- 1.393515 until Spencer floored the strength of a base
#: in tension at zero (``settings.advanced.zero_strength_in_tension``): -1.4e-6.
_SEARCH_FOS = 1.393513


def _planar(optimize):
    p = Project("D260")
    p.boundaries.append(Boundary(
        polyline=Polyline([Vertex(0, 0), Vertex(40, 0), Vertex(40, 10),
                           Vertex(10, 10)], closed=True),
        btype=BoundaryType.EXTERNAL))
    p.materials.append(Material(name="Soil", unit_weight=20.0,
                                strength=MohrCoulomb(cohesion=20.0,
                                                     friction_angle=30.0)))
    joint = Material(name="Joint", unit_weight=20.0,
                     strength=MohrCoulomb(cohesion=5.0, friction_angle=20.0))
    p.materials.append(joint)
    p.boundaries.append(Boundary(
        polyline=Polyline([Vertex(2, 2), Vertex(30, 10)]),
        btype=BoundaryType.WEAK_LAYER, material_id=joint.id))
    p.settings.methods.num_slices = 40
    s = p.settings.search
    s.surface_type, s.search_method, s.path_num_surfaces = (
        "non_circular", "path", 50)
    s.optimize_enabled = optimize
    return p


def _composite():
    """A base the walk cannot move: a composite surface, which has a circle
    and a bedrock but no polyline of its own (v0.1.528, D260)."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import CompositeSurface, SlipCircle
    circle = SlipCircle(centre_x=120.0, centre_y=90.0, radius=80.0)
    circle.x_left, circle.x_right = 45.0, 158.0
    return CompositeSurface(
        circle=circle, bedrock=Polyline(vertices=[Vertex(0.0, 15.0),
                                                  Vertex(180.0, 15.0)]),
        x_left=45.0, x_right=158.0)


_RUNS: dict = {}


def _run(optimize):
    """The search on the planar joint, once per state of the box."""
    if optimize not in _RUNS:
        from ogr_slip2d.analysis_runner import build_search
        p = _planar(optimize)
        search = build_search(p, "spencer")
        _RUNS[optimize] = (p, search, search.run(p))
    return _RUNS[optimize]


class TestTheBoxMovesTheNumber:

    def test_unticked_the_search_answers_alone(self):
        _p, _s, res = _run(False)
        assert res.optimized is None
        assert round(res.critical.fos, 6) == _SEARCH_FOS

    def test_ticked_the_clipped_critical_surface_is_walked(self):
        from ogr_slip2d.surface import WeakLayerSurface
        _p, _s, res = _run(True)
        assert res.optimized is not None
        assert isinstance(res.optimized.surface, WeakLayerSurface)
        assert res.optimized.fos < _SEARCH_FOS - 0.01
        assert res.critical is res.optimized

    def test_it_is_the_walk_of_the_base(self):
        from ogr_slip2d.optimize import optimize_surface
        _p0, _s0, unticked = _run(False)
        p, search, res = _run(True)
        start = unticked.critical.surface.base
        walk = replace(search.optimize, seed=search.optimize_seed)
        with p.regions_frozen():
            _s, r, _rep = optimize_surface(p, search, start, walk)
        assert r.fos == res.optimized.fos


class TestTheOtherPaths:

    def test_several_minima_take_the_base(self):
        from ogr_slip2d.search import BaseSearch
        from ogr_slip2d.surface import SlipCircle, SlipSurface, WeakLayerSurface
        poly = SlipSurface(polyline=Polyline([Vertex(2, 2), Vertex(16, 1),
                                              Vertex(30, 10)]))
        assert BaseSearch._as_optimisable(WeakLayerSurface(base=poly),
                                          12) is poly
        circle = SlipCircle(20.0, 30.0, 25.0)
        circle.x_left, circle.x_right = 5.0, 35.0
        walked = BaseSearch._as_optimisable(WeakLayerSurface(base=circle), 12)
        assert walked is not None and len(walked.polyline.vertices) == 13
        assert BaseSearch._as_optimisable(
            WeakLayerSurface(base=_composite()), 12) is None

    def test_a_base_the_walk_cannot_move_is_said(self):
        import ogr_slip2d.search_note_messages as SN
        from ogr_slip2d.surface import WeakLayerSurface
        _p, search, _res = _run(True)
        crit = types.SimpleNamespace(
            surface=WeakLayerSurface(base=_composite()),
            is_valid=True, admissible=True, fos=1.0)
        result = types.SimpleNamespace(minima=None, critical=crit,
                                       evaluations=[crit], optimized=None)
        saved = getattr(search, "_pending_notes", None)
        search._pending_notes = []
        try:
            search._optimize_result(_p, result)
            codes = [getattr(n, "code", None) for n in search._pending_notes]
        finally:
            search._pending_notes = saved
        assert SN.OPT_WEAK_LAYER_NOT_WALKED in codes
        assert result.optimized is None

    def test_the_door_of_the_menu_and_the_agent_walks_the_base(self):
        from ogr_slip2d.analysis_runner import run_configured_optimization
        from ogr_slip2d.optimize import optimisation_refusal
        from ogr_slip2d.surface import WeakLayerSurface
        p, _s, unticked = _run(False)
        crit = unticked.critical
        assert optimisation_refusal(crit.surface) is None
        _best, res, rep, _f, _w = run_configured_optimization(
            p, "spencer", crit.surface, max_iterations=200)
        assert "error" not in rep.notes
        assert isinstance(res.surface, WeakLayerSurface)
        assert res.fos < crit.fos

    def test_the_agent_optimises_it(self):
        # ``optimize_run`` answered Conflict until 0.1.527; its job goes
        # through ``run_configured_optimization`` in a subprocess
        import atexit

        from ogr_api import Workspace, call
        ws = Workspace()
        atexit.register(ws.shutdown)
        p = _planar(False)
        p.settings.methods.enabled_methods = ["spencer"]
        pid = ws.add(p).id
        run = call(ws, "analysis_run", project_id=pid, wait_seconds=300)
        start = run["summary"]["methods"][0]["critical"]["fos"]
        out = call(ws, "optimize_run", result_id=run["result_id"],
                   max_iterations=150, wait_seconds=300)
        assert out["summary"]["final_fos"] < start
        opt = call(ws, "results_get", result_id=out["result_id"],
                   view="critical")["critical"]["spencer"]
        assert opt["surface"]["type"] == "weak_layer"
