# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D498 (v0.1.553): a reinforcement resists a sense of sliding, it does not
supply one. A surface that does not slide without its supports does not slide
with them.

The invariant
-------------
Every method resolves the supports with ``slide_sign``, the sign of the
surface's own driving sum ``sum W(1 + kv) sin a``. On an arc that is symmetric
about its centre on a level crest, that sum is rounding noise (1.8e-13 on bank
problem 85), and so is its sign. Up to v0.1.552, with the noise at -1, an
ACTIVE tieback was resolved as adding to the driving moment. The arc, which
every method refuses without the tieback ("zero driving"), got a factor with
it. Bishop and the Ordinary gave 1.288 and won the Bishop search of problem 85
against the reference's 1.558. Both Janbus, Spencer and GLE also gave factors.

Now a surface with no sense of its own gets no support terms, and every method
gives it the verdict it gives the same surface without supports.

The reference (rule 1)
----------------------
An identity: the verdict on such an arc, with its supports, IS the verdict
without them, for every method, either way round the tieback is drawn. A
control, so the rule cannot pass by switching supports off everywhere: a slope
circle, which does slide, still feels the tieback, and its factor moves. And
the defect is real: with the rule switched off, at least one arc gets a factor
from the tieback.

Model: bank problem 85 (active), phi = 0. Face (15, 10)-(25, 30), crest y = 30
to x = 57, a horizontal grouted tieback at y = 20 from x = 20 to 57. Arcs
centred at y = 31 with R = 11.101: both ends on the crest, bottom at 19.9,
across the tieback.
"""
from __future__ import annotations

_R = 11.101068595141607
_CENTRES = (37.3, 39.7778, 40.7877, 42.5556, 44.1, 45.5)
_METHODS = ("ordinary_fellenius", "bishop_simplified", "janbu_simplified",
            "janbu_corrected", "spencer", "gle_morgenstern_price")


def _project(supported=True, reverse=False):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  GroutedTieback, SupportInstance)

    ext = Polyline(vertices=[Vertex(15.0, 10.0), Vertex(57.0, 10.0),
                             Vertex(57.0, 30.0), Vertex(25.0, 30.0)],
                   closed=True)
    ext.ensure_ccw()
    p = Project("D498")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Clay", unit_weight=18.0,
                            strength=MohrCoulomb(cohesion=50.0,
                                                 friction_angle=0.0))]
    p.resolve_regions()
    if supported:
        t = GroutedTieback(tensile_capacity=900.0, plate_capacity=900.0,
                           bond_strength=900.0, bond_length_percent=100.0,
                           out_of_plane_spacing=1.0)
        p.support_types = [t]
        head, tail = (20.0, 20.0), (57.0, 20.0)
        if reverse:
            head, tail = tail, head
        p.supports = [SupportInstance(
            type_id="grouted_tieback", type_ref=t.id,
            head=Vertex(*head), tail=Vertex(*tail),
            force_application=ForceApplication.ACTIVE,
            orientation=ForceOrientation.PARALLEL_TO_SUPPORT)]
    p.settings.methods.num_slices = 25
    return p


def _verdicts(p, cx, cy=31.0, r=_R):
    from ogr_slip2d.analysis_runner import evaluate_surfaces
    from ogr_slip2d.surface import SlipCircle
    res = evaluate_surfaces(p, SlipCircle(centre_x=cx, centre_y=cy,
                                          radius=r), list(_METHODS)).results
    return {m: (None if v.fos is None else round(v.fos, 9),
                v.reason) for m, v in res.items()}


_CACHE: dict = {}


def _bare(cx):
    key = ("bare", cx)
    if key not in _CACHE:
        _CACHE[key] = _verdicts(_project(supported=False), cx)
    return _CACHE[key]


class TestNoSenseNoSupport:

    def test_the_arcs_do_not_slide_without_the_tieback(self):
        for cx in _CENTRES:
            for m, (fos, _why) in _bare(cx).items():
                assert fos is None, (cx, m, fos)

    def test_with_the_tieback_the_verdict_is_the_same(self):
        for reverse in (False, True):
            p = _project(reverse=reverse)
            for cx in _CENTRES:
                assert _verdicts(p, cx) == _bare(cx), (reverse, cx)

    def test_the_defect_is_real_with_the_rule_off(self):
        from ogr_slip2d import support_integration as si
        was = si.NO_SENSE_NO_SUPPORT
        si.NO_SENSE_NO_SUPPORT = False
        try:
            p = _project()
            given = [(cx, m) for cx in _CENTRES
                     for m, (fos, _w) in _verdicts(p, cx).items()
                     if fos is not None]
        finally:
            si.NO_SENSE_NO_SUPPORT = was
        assert given, "no arc got a factor from the tieback with the rule off"

    def test_a_slope_circle_still_feels_the_tieback(self):
        # the reference's critical circle of problem 85 (active): from the
        # toe (15.1) to the crest (40.0), across the tieback
        cx, cy, r = 17.555555555555557, 32.72222222222222, 22.559694672695727
        bare = _verdicts(_project(supported=False), cx, cy, r)
        held = _verdicts(_project(), cx, cy, r)
        for m in ("bishop_simplified", "spencer"):
            assert bare[m][0] is not None and held[m][0] is not None, m
            assert held[m][0] > bare[m][0] * 1.01, (m, bare[m], held[m])
