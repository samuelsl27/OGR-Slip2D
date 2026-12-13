# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D492 (v0.1.559): the inter-slice thrust test reads the SOIL's normal force on
the faces a support's bar holds, and a run says when its lowest surface was
inadmissible and passed over.

The invariants
--------------
1. The engine applies a support's whole force on the one slice whose base it
   crosses (the reference's default). The slices between that slice and the
   plate at the face hang from it, and their faces come out in tension that
   the BAR carries. On those faces, and only those (strictly between the
   crossing and the head, with the head on the mass's side), the test adds
   the bar's horizontal force back. Bank problem 059 (slope 5): the mass the
   reference analyses was inadmissible for that tension alone and the search
   published another mass of the same circle (0.9758 against 0.5958); with
   this, 0.5959 (in the bank, not reproduced here).
2. ``SearchResult.critical_any`` is the lowest valid surface whatever its
   admissibility, including the inadmissible mass ``_best_of_masses`` passed
   over, and the run warns when it is below ``critical``.

The references (rule 1)
-----------------------
Identities: the held faces are exactly the slice boundaries strictly between
the crossing and the head, each with ``slide_sign * F_h`` of the support; a
surface with no support has none and its test is the one of v0.1.558; and the
soil thrust of a held face is the inter-slice thrust plus that force.

Model: the geometry of problem 059, slope 5 (a 20 high vertical face at x = 0,
crest rising to the right), dry, c = 0, phi = 30, gamma = 120, and its one
active grouted tieback from the face (0, 12); the reference's critical
Spencer circle (-30.872; 31.315) R 43.975 cuts the ground in two masses.
"""
from __future__ import annotations

_C = (-30.8724727685724, 31.315327591617, 43.9745302777529)


def _model(reversed_bolt=False, supported=True):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  GroutedTieback, SupportInstance)
    pts = [(-10, 0), (-50, -14.559), (-50, -30), (40, -30), (40, 34.559),
           (0, 20), (0, 0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("held")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=120,
                            strength=MohrCoulomb(cohesion=0,
                                                 friction_angle=30))]
    if supported:
        t = GroutedTieback(tensile_capacity=184077.69,
                           plate_capacity=184077.69, bond_strength=5000,
                           bond_length_percent=59.46, out_of_plane_spacing=8)
        head, tail = (0.0, 12.0), (35.7392555726955, 2.42369533120673)
        if reversed_bolt:
            head, tail = tail, head
        p.support_types = [t]
        p.supports = [SupportInstance(
            type_id="grouted_tieback", type_ref=t.id, head=Vertex(*head),
            tail=Vertex(*tail), force_application=ForceApplication.ACTIVE,
            orientation=ForceOrientation.PARALLEL_TO_SUPPORT)]
    return p


def _circle():
    from ogr_slip2d.surface import SlipCircle
    return SlipCircle(centre_x=_C[0], centre_y=_C[1], radius=_C[2])


def _spencer(p, held=True):
    from ogr_slip2d import support_integration as si
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.search import GridSearch
    old = si.HELD_BY_SUPPORT
    si.HELD_BY_SUPPORT = held
    try:
        g = GridSearch(method=method_registry()["spencer"](), num_slices=30,
                       min_area=0.0)
        return g.evaluate_circle(p, _circle())
    finally:
        si.HELD_BY_SUPPORT = old


def _right_mass():
    """The mass the reference analyses, x from 0 to 12.58, with its terms."""
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.slicer import slice_surface
    p = _model()
    g = GridSearch(method=method_registry()["spencer"](), num_slices=30,
                   min_area=0.0)
    for cand in g._candidate_surfaces(p, _circle()):
        sl = slice_surface(p, cand, num_slices=30)
        if sl is not None and sl.slices[0].base_x_left > -1e-6:
            return p, cand, sl
    raise AssertionError("no mass from x = 0")


class TestTheHeldFaces:

    def test_the_mass_the_reference_analyses_is_admissible(self):
        r = _spencer(_model())
        assert r is not None and r.is_valid
        assert abs(r.slices.slices[0].base_x_left) < 1e-6, (
            r.slices.slices[0].base_x_left)
        assert r.admissible

    def test_the_switch_brings_back_the_other_mass(self):
        # Rule 7: off, the reference's mass is inadmissible and the other
        # mass of the circle is published.
        r = _spencer(_model(), held=False)
        assert r.slices.slices[0].base_x_left < -40.0
        low = getattr(r, "lower_inadmissible", None)
        assert low is not None and not low.admissible
        assert low.fos < r.fos

    def test_the_held_faces_are_those_between_the_crossing_and_the_head(self):
        from ogr_slip2d.support_integration import (compute_support_effects,
                                                    resolve_support_terms)
        p, cand, sl = _right_mass()
        terms = resolve_support_terms(p, cand, sl, 1.0)
        (eff,) = compute_support_effects(p, cand, sl)
        edges = [s.base_x_left for s in sl.slices]
        expected = [k for k in range(1, len(sl.slices))
                    if 0.0 < edges[k] < eff.intersection_x]
        assert [k for k, _h in terms.held_boundaries] == expected
        assert expected, "the premise: the bar runs through some faces"
        for _k, h in terms.held_boundaries:
            assert abs(h - eff.force_h) < 1e-9 * abs(eff.force_h)

    def test_a_bolt_into_the_stable_ground_holds_nothing(self):
        from ogr_slip2d.support_integration import resolve_support_terms
        p, cand, sl = _right_mass()
        q = _model(reversed_bolt=True)
        terms = resolve_support_terms(q, cand, sl, 1.0)
        assert terms.held_boundaries == ()

    def test_the_soil_thrust_adds_the_bar_back(self):
        from types import SimpleNamespace
        from ogr_slip2d.interslice import _interior_thrust, thrust_margin
        state = SimpleNamespace(boundary_e=[0.0, -5.0, -3.0, 4.0, 0.0])
        assert _interior_thrust(state) == [-5.0, -3.0, 4.0]
        assert _interior_thrust(state, {1: 10.0, 2: 10.0}) == [5.0, 7.0, 4.0]
        assert thrust_margin(state, {1: 10.0, 2: 10.0}) == 1.0

    def test_no_support_no_change(self):
        from ogr_slip2d.interslice import GLESystem
        p, cand, sl = _right_mass()
        bare = _model(supported=False)
        a = _spencer(bare, held=True)
        b = _spencer(bare, held=False)
        assert a.fos == b.fos and a.admissible == b.admissible
        system = GLESystem(sl.slices, [1.0] * (len(sl.slices) + 1), 0.0, 0.0,
                           1.0, _C[2], _C[1])
        assert not system.thrust_exempt


class TestTheRunSaysSo:

    def _result(self):
        from ogr_slip2d.search import SearchResult
        r = _spencer(_model(), held=False)
        sr = SearchResult(method_id="spencer", evaluations=[r], valid_count=1)
        return sr, r

    def test_critical_any_holds_the_passed_over_mass(self):
        sr, r = self._result()
        assert sr.critical is r
        assert sr.critical_any is r.lower_inadmissible
        assert sr.lower_inadmissible_critical is r.lower_inadmissible

    def test_the_note_names_both_factors(self):
        from ogr_slip2d.analysis_runner import lower_inadmissible_note
        sr, r = self._result()
        (note,) = lower_inadmissible_note(sr)
        assert "%.4f" % r.lower_inadmissible.fos in note
        assert "%.4f" % r.fos in note

    def test_no_note_when_the_lowest_is_published(self):
        from ogr_slip2d.analysis_runner import lower_inadmissible_note
        from ogr_slip2d.search import SearchResult
        r = _spencer(_model())
        sr = SearchResult(method_id="spencer", evaluations=[r], valid_count=1)
        assert sr.lower_inadmissible_critical is None
        assert lower_inadmissible_note(sr) == []
