# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D491 (v0.1.554): with Slope Limits declared, the slope face is a segment of
the ground being searched, never a side of the model.

The invariant
-------------
The ground profile (``ogr_core.geometry.ground_surface``) takes, for each x,
the highest edge of the External Boundary. A side that is not exactly
vertical is then ground, and it is the steepest segment of the profile. On
bank problem 105 the sides drift 0.1 m over 354 m (89.98 deg), the face was
the left side, the frame of the Particle Swarm was 0.25 m wide, and 2500 of
2500 particles were invalid. ``slope_face`` now chooses among the segments
that overlap the span of the Slope Limits by a positive length, and all five
of its readers pass their limits.

The reference (rule 1)
----------------------
An invariance. The same slope drawn with exactly vertical sides, and with
sides that drift by 1e-3 of the height, has the same face, the same toe and
crest and the same frame once its limits are the crest corners, which is
where the reference puts them. Without limits nothing changes: the drifting
model still reads its side, which is what the core's ground profile says the
ground is (reported to OGR-Core).

Models: floor y = 0, a 45 deg face from the toe (40, 20) to the crest
(60, 40), ground y = 20 to the left and y = 40 to the right, sides at x = 0
and x = 100. In the drifting model the left side runs from (0, 0) to
(0.02, 20) and the right one from (100, 0) to (99.96, 40).
"""
from __future__ import annotations


def _model(drift: bool):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project

    xl, xr = (0.02, 99.96) if drift else (0.0, 100.0)
    pts = [(0.0, 0.0), (100.0, 0.0), (xr, 40.0), (60.0, 40.0), (40.0, 20.0),
           (xl, 20.0)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D491")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Soil", unit_weight=19.0,
                            strength=MohrCoulomb(cohesion=10.0,
                                                 friction_angle=28.0))]
    p.resolve_regions()
    return p, ((xl, xr),)


def _frame(drift, use_limits):
    from ogr_slip2d.search import slope_frame
    p, limits = _model(drift)
    return slope_frame(p, -45.0, None, limits if use_limits else None)


def _key(f):
    """What the face decides: the toe/crest split, the side and the angle.

    v0.1.567 (D491) -- the outer ends of the two windows are no longer the
    face's: they are the Slope Limits (the ground without them), so they
    differ by the drift itself and are checked apart, in
    ``_outer``.
    """
    split = f.toe_x1 if f.to_right else f.toe_x0
    return (round(split, 9), f.to_right, round(f.beta_deg, 9))


def _outer(f):
    lo = f.toe_x0 if f.to_right else f.crest_x0
    hi = f.crest_x1 if f.to_right else f.toe_x1
    return (round(lo, 9), round(hi, 9))


class TestTheFaceIsInsideTheLimits:

    def test_the_drifting_side_was_read_as_the_face(self):
        f = _frame(drift=True, use_limits=False)
        assert f.beta_deg > 89.0, f.beta_deg

    def test_with_limits_the_frame_is_the_vertical_one(self):
        straight = _frame(drift=False, use_limits=False)
        assert abs(straight.beta_deg - 45.0) < 1e-9
        assert _key(_frame(drift=True, use_limits=True)) == _key(straight)
        assert _key(_frame(drift=False, use_limits=True)) == _key(straight)
        # the windows reach the limits, which are the crest corners
        assert _outer(_frame(drift=True, use_limits=True)) == (0.02, 99.96)
        assert _outer(straight) == (0.0, 100.0)

    def test_every_reader_gets_the_same_face(self):
        from ogr_slip2d.failure_direction import slope_face
        from ogr_slip2d.search import PathSearch
        p, limits = _model(drift=True)
        top = PathSearch._ground_profile(p.external_boundary().polyline.vertices)
        lo, hi = slope_face(top, p, limits)
        assert {(top[lo].x, top[lo].y), (top[hi].x, top[hi].y)} == {
            (40.0, 20.0), (60.0, 40.0)}

    def test_the_swarm_finds_surfaces(self):
        from ogr_slip2d.analysis_runner import build_search
        p, ((xl, xr),) = _model(drift=True)
        s = p.settings.search
        s.search_method = "particle_swarm"
        s.surface_type = "non_circular"
        s.slope_limit_left, s.slope_limit_right = xl, xr
        s.pso_num_particles = 10
        s.pso_num_iterations = 3
        p.settings.advanced.parallel_search = False
        r = build_search(p, "bishop_simplified").run(p)
        assert r.valid_count > 0, (r.valid_count, r.invalid_count, r.notes)
