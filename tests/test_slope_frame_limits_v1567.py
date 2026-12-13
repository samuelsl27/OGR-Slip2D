# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D491 (v0.1.567): the Slope Search and the Particle Swarm draw their two
points over the Slope Limits, the whole ground when none are declared.

The invariant
-------------
Both searches build a circle from a point on the toe side, a point on the
crest side and an angle at the toe (``SlopeFrame``). Until v0.1.566 the two
points were drawn in windows sized by the steepest segment of the ground:
the face, 0.8 of its width beyond the toe and 1.5 beyond the crest. The
reference documents the two points as drawn within the Slope Limits. On a
benched slope the steepest segment is one bench, and a mechanism through
the whole slope daylights far outside those windows: bank problem 105
(benches over x = 0.1..699.6) reported Spencer 2.64 against the
reference's 1.08 because its critical surface, from x = 77 to 679, could
not be drawn. Now the two windows keep the face's split between toe and
crest and reach the limits.

The reference (rule 1)
----------------------
Consistency with a validated path: the Grid Search, which does not use the
frame, on the same model. The model is undrained (phi = 0), four 10 m
benches, so the bench slides are stable (about 3.9) and the critical is a
deep circle through the whole slope (1.2986 by the grid, from x = 2.7 to
147.8). With the frame over the limits the Slope Search reaches the grid's
minimum within 0.5 % and the swarm within 10 % (it converges on a budget,
and 30 x 20 particles is a small one); with the windows of v0.1.566 both
stay near 3.9, the bench slide (``FRAME_SPANS_SLOPE_LIMITS`` off, rule 7).

Cost: about 12 s, most of it the grid, computed once for the file. It is
the reference the two searches are checked against.
"""
from __future__ import annotations

import contextlib

_SHARED = {}


def _model():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project

    # four 10 m benches, faces 5 m wide but the second (4 m, the steepest
    # segment, so the face), berms 20 m wide
    pts = [(0, -20), (180, -20), (180, 0), (130, 0), (125, 10), (105, 10),
           (101, 20), (81, 20), (76, 30), (56, 30), (51, 40), (0, 40)]
    ext = Polyline(vertices=[Vertex(x, y) for x, y in pts], closed=True)
    ext.ensure_ccw()
    p = Project("D491 benches")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="Clay", unit_weight=19.0,
                            strength=MohrCoulomb(cohesion=150.0,
                                                 friction_angle=0.0))]
    p.resolve_regions()
    return p


@contextlib.contextmanager
def _frame_spans(value):
    from ogr_slip2d import search as S
    old = S.FRAME_SPANS_SLOPE_LIMITS
    S.FRAME_SPANS_SLOPE_LIMITS = value
    try:
        yield
    finally:
        S.FRAME_SPANS_SLOPE_LIMITS = old


def _grid_minimum():
    """The Grid Search's minimum, under 400 circles so no pool opens."""
    if "grid" not in _SHARED:
        from ogr_slip2d import BishopSimplified
        from ogr_slip2d.search import GridSearch
        r = GridSearch(method=BishopSimplified(), num_slices=30,
                       x_min=70, x_max=110, y_min=54, y_max=94, nx=8, ny=8,
                       radius_increment=4).run(_model())
        _SHARED["grid"] = r.min_fos
    return _SHARED["grid"]


def _slope(seed=1):
    from ogr_slip2d import BishopSimplified
    from ogr_slip2d.search import SlopeSearch
    return SlopeSearch(method=BishopSimplified(), num_slices=30,
                       num_surfaces=100, seed=seed).run(_model())


def _swarm(seed=2):
    from ogr_slip2d import BishopSimplified
    from ogr_slip2d.particle_swarm import ParticleSwarmSearch
    return ParticleSwarmSearch(method=BishopSimplified(), num_slices=30,
                               num_particles=30, num_iterations=20,
                               seed=seed).run(_model())


def _ends(result):
    sl = result.critical.slices
    return (sl[0].base_x_left, sl[-1].base_x_right)


def _windows(f):
    return (min(f.toe_x0, f.crest_x0), max(f.toe_x1, f.crest_x1),
            f.toe_x1 if f.to_right else f.toe_x0)


class TestTheFrameIsTheLimits:

    def test_without_limits_the_windows_are_the_ground(self):
        from ogr_slip2d.search import slope_frame
        lo, hi, split = _windows(slope_frame(_model()))
        assert (lo, hi) == (0.0, 180.0)
        assert abs(split - (105 - 0.6 * 4)) < 1e-9   # the face's split

    def test_with_limits_the_windows_are_the_limits(self):
        from ogr_slip2d.search import slope_frame
        lo, hi, split = _windows(slope_frame(_model(), -45.0, None,
                                             ((20.0, 160.0),)))
        assert (lo, hi) == (20.0, 160.0)
        assert abs(split - (105 - 0.6 * 4)) < 1e-9

    def test_off_the_windows_are_the_face(self):
        from ogr_slip2d.search import slope_frame
        with _frame_spans(False):
            lo, hi, split = _windows(slope_frame(_model()))
        assert abs(lo - (101 - 1.5 * 4)) < 1e-9
        assert abs(hi - (105 + 0.8 * 4)) < 1e-9
        assert abs(split - (105 - 0.6 * 4)) < 1e-9


class TestTheSearchesReachTheDeepMechanism:

    def test_the_slope_search_reaches_the_grid_minimum(self):
        grid = _grid_minimum()
        assert abs(grid - 1.2986) < 5e-4, grid   # the premise, measured
        r = _slope()
        assert abs(r.min_fos - grid) / grid < 0.005, (r.min_fos, grid)
        ends = _ends(r)
        assert ends[0] < 95.0 and ends[1] > 108.2, ends   # outside the face

    def test_the_swarm_reaches_the_deep_mechanism(self):
        grid = _grid_minimum()
        r = _swarm()
        assert r.min_fos < 1.10 * grid, (r.min_fos, grid)
        ends = _ends(r)
        assert ends[0] < 95.0 and ends[1] > 108.2, ends   # outside the face

    def test_off_neither_does(self):
        # Seed 2 for both. Off, the Slope Search with seed 1 reached 1.420:
        # a circle through two points in the face windows can still
        # re-emerge far out, and its walk found one. Seeds 2 and 3 stay at
        # 3.87, and the swarm at 3.97-4.07 with seeds 1 to 3.
        grid = _grid_minimum()
        with _frame_spans(False):
            slope, swarm = _slope(seed=2), _swarm(seed=2)
        assert slope.min_fos > 2.0 * grid, slope.min_fos
        assert swarm.min_fos > 2.0 * grid, swarm.min_fos
