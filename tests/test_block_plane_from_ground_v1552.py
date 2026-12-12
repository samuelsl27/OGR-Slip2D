# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D490 (v0.1.552): a Block Search object ON the ground gives a single plane,
and the plane is a surface.

The invariant
-------------
A Block Search point on the ground is its own exit on the side whose ray
points into the air, so that projection adds no vertex. The trial surface is
then two vertices: the object and the exit on the other side. Until v0.1.551
the search refused every trial with fewer than three vertices. On bank
problem 110 (a point at the toe of a wall) that was every surface that
daylit, and the row had no datum. Two vertices are now enough.

The reference (rule 1)
----------------------
A closed form, the Culmann (1866) planar wedge: a rigid block on one plane of
inclination alpha and length L, dry, Mohr-Coulomb,

    F = (c L + W cos(alpha) tan(phi)) / (W sin(alpha)).

Spencer (1967) satisfies force equilibrium on every slice. Every base lies on
the same plane, so summing the slices gives the block's equilibrium exactly,
whatever the interslice forces are, and its factor is Culmann's.

Model: floor y = 0; ground (0, 10) - toe (20, 10) - crest (30, 20) -
(50, 20), a 45 deg face. Block point at the toe vertex, left projection
135 deg (into the air: the toe is its own exit), right projection 30 deg (into
the soil, out on the crest at x = 20 + 10 / tan 30). gamma = 20, c = 10,
phi = 30.
"""
from __future__ import annotations

import math

_GAMMA, _C, _PHI = 20.0, 10.0, 30.0
_TOE = (20.0, 10.0)
_ALPHA = 30.0


def _culmann() -> float:
    a = math.radians(_ALPHA)
    x_exit = _TOE[0] + 10.0 / math.tan(a)
    # the wedge: toe, crest corner (30, 20), exit on the crest
    area = 0.5 * (x_exit - 30.0) * 10.0
    w = _GAMMA * area
    length = math.hypot(x_exit - _TOE[0], 10.0)
    return ((_C * length + w * math.cos(a) * math.tan(math.radians(_PHI)))
            / (w * math.sin(a)))


def _model():
    from ogr_core.geometry import (BlockObjectKind, BlockObjectSpec,
                                   Boundary, BoundaryType, Polyline, Vertex)
    from ogr_core.materials import Material
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project

    p = Project("D490")
    pts = [(0.0, 0.0), (50.0, 0.0), (50.0, 20.0), (30.0, 20.0), _TOE,
           (0.0, 10.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Soil", unit_weight=_GAMMA,
                            strength=MohrCoulomb(cohesion=_C,
                                                 friction_angle=_PHI))]
    p.resolve_regions()
    point = Boundary(polyline=Polyline(vertices=[Vertex(*_TOE)],
                                       closed=False),
                     btype=BoundaryType.BLOCK_SEARCH_OBJECT)
    point.block_object = BlockObjectSpec(BlockObjectKind.POINT)
    p.add_boundary(point)
    p.settings.methods.tolerance = 1e-6
    p.settings.methods.max_iterations = 200
    return p


_RUN: dict = {}


def _search_run():
    if "r" not in _RUN:
        from ogr_slip2d.analysis_runner import build_search
        p = _model()
        s = p.settings.search
        s.search_method = "block"
        s.surface_type = "non_circular"
        s.block_num_surfaces = 20
        s.block_left_start_angle_deg = s.block_left_end_angle_deg = 135.0
        s.block_right_start_angle_deg = s.block_right_end_angle_deg = _ALPHA
        p.settings.advanced.parallel_search = False
        # the project's tolerance (1e-6) reaches the method this way
        _RUN["r"] = build_search(p, "spencer").run(p)
    return _RUN["r"]


class TestThePlaneFromAGroundPoint:

    def test_the_search_generates_the_plane(self):
        r = _search_run()
        assert r.valid_count == 20, (r.valid_count, r.invalid_count, r.notes)
        verts = [(v.x, v.y) for v in r.critical.surface.polyline.vertices]
        assert len(verts) == 2, verts
        assert verts[0] == _TOE
        x_exit = _TOE[0] + 10.0 / math.tan(math.radians(_ALPHA))
        assert abs(verts[1][0] - x_exit) < 1e-6 * 50.0, verts
        assert abs(verts[1][1] - 20.0) < 1e-6 * 50.0, verts

    def test_its_factor_is_culmanns(self):
        r = _search_run()
        f = _culmann()
        assert abs(r.critical.fos - f) < 1e-4 * f, (r.critical.fos, f)
