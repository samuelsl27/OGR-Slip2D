# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D536 (v0.1.560): a slice base in tension resists with ``max(0, c + sigma'
tan phi)``, never with a negative strength. Here for the prescribed-
inclination family (Corps of Engineers #1 and #2, Lowe-Karafiath), the method
of D485.

The invariants
--------------
1. A base whose strength at the state of the march would be negative is
   solved with no soil shear on it. Cohesion is kept while c + sigma' tan phi
   stays positive. Each such slice is published in
   ``details["tension_zero_strength"]`` with a strength of 0.
2. The interpretation's inter-slice march rebuilds the state the method
   solved: those slices are marched with no base shear too, and the march
   closes.
3. A surface with no such base gives the same factor bit for bit with the
   rule on and off.

The reference (rule 1)
----------------------
Verification problem 51 of the reference program's manual: Zhu (2003), four
layers, a dry tension crack at y = 25, a water table and kh = 0.1, on the
given circle (18.058; 66.744) R 86 with 100 slices. The model is the one of
the reference program's own input file: layer 4 is c = 40, phi = 28,
gamma = 18.8, which the manual's table omits. The reference program's
results for that file on that circle: Corps #2 1.42211, Lowe-Karafiath
1.28842, Corps #1 1.26988. Its result file also says WHY Corps #2 differs:
on its three crest slices the base normal is in tension and both parts of
the base strength are stored as zero. Without the floor OGR gave Corps #2
1.39766 (-1.72 %) and Lowe-Karafiath 1.28698 (-0.11 %).

Cost: six evaluations of one 100-slice circle, about a second.
"""
from __future__ import annotations

import math

_CIRCLE = (18.0582696079943, 66.7444717444717, 86.0)
_REF = {"corps_engineers_2": 1.42211, "lowe_karafiath": 1.28842,
        "corps_engineers_1": 1.26988}


def _zhu():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.geometry.tension_crack import (TensionCrackProperties,
                                                 WaterLevelMode)
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    def line(pts, closed=False):
        return Polyline(vertices=[Vertex(x, y) for x, y in pts],
                        closed=closed)

    p = Project("Zhu 2003")
    ext = line([(-40, -30), (100, -30), (100, 30), (60, 30), (40, 20),
                (10, 5), (0, 0), (-40, 0)], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    for pts in ([(40, 20), (100, 20)], [(10, 5), (100, 5)],
                [(-40, -15), (100, -6.25)]):
        p.add_boundary(Boundary(polyline=line(pts),
                                btype=BoundaryType.MATERIAL))
    p.add_boundary(Boundary(
        polyline=line([(-40, 0), (0, 0), (8, 3), (20, 7), (30, 10),
                       (43, 12), (55, 14), (70, 15), (100, 15)]),
        btype=BoundaryType.WATER_TABLE))
    p.add_boundary(Boundary(polyline=line([(50, 25), (100, 25)]),
                            btype=BoundaryType.TENSION_CRACK))
    p.tension_crack_properties = TensionCrackProperties(
        mode=WaterLevelMode.DRY)
    mats = [Material(name=n, unit_weight=g, sat_unit_weight=g,
                     strength=MohrCoulomb(cohesion=c, friction_angle=phi),
                     pore_pressure=PorePressureType.WATER_TABLE)
            for n, c, phi, g in (("Layer 1", 20.0, 32.0, 18.2),
                                 ("Layer 2", 25.0, 30.0, 18.0),
                                 ("Layer 3", 40.0, 18.0, 18.5),
                                 ("Layer 4", 40.0, 28.0, 18.8))]
    p.materials = mats
    for x, y, i in ((75.0, 25.0, 0), (62.5, 12.5, 1), (30.0, -2.5, 2),
                    (30.0, -22.5, 3)):
        p.assign_material_at(x, y, mats[i].id)
    p.seismic.kh = 0.1
    p.seismic.enabled = True
    p.settings.methods.num_slices = 100
    p.settings.methods.tolerance = 0.001
    return p


def _evaluate(method_id, project=None, on=True, circle=_CIRCLE):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    p = project if project is not None else _zhu()
    # v0.1.566 -- the floor is the project's setting (OGR-Core 0.2.27); it
    # was a module switch until 0.1.565.
    p.settings.advanced.zero_strength_in_tension = on
    n = p.settings.methods.num_slices
    gs = GridSearch(method=build_method(p, method_id, n), num_slices=n,
                    min_area=0.0)
    cx, cy, r = circle
    return gs.evaluate_circle(p, SlipCircle(centre_x=cx, centre_y=cy,
                                            radius=r))


_CACHE: dict = {}


def _res(method_id, on=True):
    key = (method_id, on)
    if key not in _CACHE:
        _CACHE[key] = _evaluate(method_id, on=on)
    return _CACHE[key]


def _rel(a, b):
    return abs(a - b) / b


class TestTheReferenceOfProblem51:
    def test_corps_2_reaches_the_reference(self):
        r = _res("corps_engineers_2")
        assert r.converged
        assert _rel(r.fos, _REF["corps_engineers_2"]) < 5e-4, r.fos

    def test_without_the_floor_corps_2_is_low(self):
        """Rule 7: the switch moves the number, and to where it was."""
        off = _res("corps_engineers_2", on=False)
        assert off.fos < _REF["corps_engineers_2"] * (1 - 0.01), off.fos

    def test_lowe_karafiath_reaches_the_reference(self):
        on = _res("lowe_karafiath")
        off = _res("lowe_karafiath", on=False)
        assert _rel(on.fos, _REF["lowe_karafiath"]) < 5e-4, on.fos
        assert _rel(off.fos, _REF["lowe_karafiath"]) > 8e-4, off.fos

    def test_corps_1_has_no_base_in_tension_and_does_not_move(self):
        """Invariant 3, on the same circle: the reference stores no zeroed
        base for Corps #1 and OGR floors none."""
        on = _res("corps_engineers_1")
        off = _res("corps_engineers_1", on=False)
        assert on.details["tension_zero_strength"] == []
        assert on.fos == off.fos
        assert _rel(on.fos, _REF["corps_engineers_1"]) < 5e-4, on.fos


class TestWhatTheMethodPublishes:
    def test_the_floored_slices_are_at_the_crest_with_no_strength(self):
        r = _res("corps_engineers_2")
        idx = r.details["tension_zero_strength"]
        assert idx, "no slice was floored"
        assert r.details["tension_floor"] is True
        slist = list(r.slices)
        for i in idx:
            s = slist[i]
            # The reference's three are between x = 57.9 and 61.8, around
            # the crest vertex (60, 30).
            assert 55.0 < 0.5 * (s.base_x_left + s.base_x_right) < 64.0
            assert r.base_shear_strength[i] == 0.0

    def test_with_the_switch_off_nothing_is_floored(self):
        off = _res("corps_engineers_2", on=False)
        assert off.details["tension_zero_strength"] == []
        assert off.details["tension_floor"] is False

    def test_the_run_says_so(self):
        from ogr_slip2d.analysis_runner import tension_zero_strength_note
        notes = tension_zero_strength_note(_res("corps_engineers_2"))
        assert len(notes) == 1
        assert "tension" in notes[0]


class TestTheInterpretationMarchesWhatWasSolved:
    def test_the_march_rebuilds_the_method_s_base_normals(self):
        """Invariant 2: on the floored bases the rebuilt state has no shear
        and the base normal the method published, and the march closes."""
        from ogr_slip2d.postprocess import compute_interslice_state
        r = _res("corps_engineers_2")
        st = compute_interslice_state(r)
        assert st.ok
        assert st.relative_closure < 1e-6, st.relative_closure
        for i in r.details["tension_zero_strength"]:
            assert st.S[i] == 0.0
            assert math.isclose(st.N[i], r.base_normal_force[i],
                                rel_tol=1e-9), (i, st.N[i])

    def test_marching_them_with_strength_does_not(self):
        """The control of the one above: marched with their negative
        strength, the floored bases get normals that leave the method's
        (measured: by 2 to 30 %; by 7 to 49 % with the ratios scaled until
        the march closed). v0.1.648 (D569): marched here, because the state
        drawn is no longer solved again but read from the result."""
        from ogr_slip2d import postprocess as pp
        r = _res("corps_engineers_2")
        d, idx = r.details, r.details["tension_zero_strength"]
        st = min((pp._march(list(r.slices),
                            [g * q for q in d["boundary_ratios"]],
                            pp.equilibrium_fos(r), d["kh"], d["kv"],
                            envelope_stress=d.get("envelope_stress"),
                            slide_sign=d["slide_sign"])
                  for g in (1.0, -1.0)), key=lambda s: s.closure)
        for i in idx:
            assert st.S[i] < 0.0
            assert abs(st.N[i] - r.base_normal_force[i]) > 0.02 * abs(
                r.base_normal_force[i]), (i, st.N[i])


class TestASurfaceWithNoBaseInTension:
    def test_a_dry_homogeneous_slope_does_not_move_by_a_bit(self):
        from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
        from ogr_core.materials import Material
        from ogr_core.materials.builtin_models import MohrCoulomb
        from ogr_core.project import Project
        p = Project("dry")
        ext = Polyline(vertices=[Vertex(x, y) for x, y in (
            (-40, -30), (100, -30), (100, 30), (60, 30), (0, 0), (-40, 0))],
            closed=True)
        ext.ensure_ccw()
        p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
        p.materials = [Material(name="soil", unit_weight=19.0,
                                strength=MohrCoulomb(cohesion=10.0,
                                                     friction_angle=30.0))]
        p.settings.methods.num_slices = 50
        for mid in ("corps_engineers_1", "corps_engineers_2",
                    "lowe_karafiath"):
            on = _evaluate(mid, project=p, on=True, circle=(30.0, 60.0, 60.0))
            off = _evaluate(mid, project=p, on=False,
                            circle=(30.0, 60.0, 60.0))
            assert on.fos is not None
            assert on.details["tension_zero_strength"] == []
            assert on.fos == off.fos, (mid, on.fos, off.fos)
