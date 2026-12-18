# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.581 -- under «Convex Surfaces Only», every surface step B of Surface
Altering proposes is convex (defect D557).

THE INVARIANT (rule 1: the property the method's source requires). The
scheme Surface Altering follows ("Structure of Surface Altering", the
document the reference's help gives; Cheng 2003; Cheng, Li & Chi 2007,
Eq. 4) keeps the slip surface convex through every transformation. Step B's
two moves -- the ends moved about a fixed interior pair
(``stretch_about_pivots``) and the pair slid along its own line
(``slide_pair``) -- are piecewise affine with their breaks at the pair, and
nothing bounded the turn there: on a surface that came from a circle a tiny
move of an end made it concave. Under a concave ceiling of some degrees
those turns are what the ceiling allows, and B needs them (projecting them
all was measured and rejected: bank 074 went from +1.6 % of the reference to
+40 %). Under «Convex Surfaces Only» the concave check refused them whole;
since v0.1.581 B's output goes there through ``convex_projection`` (C's
dynamic bounds with no displacement, the document's own rule for a point
outside them).

The cases draw arcs of circles of 8 to 25 points and B's displacements
inside the bounds ``_step_b`` gives them, from a fixed seed, and measure the
largest concave turn with the function the concave check itself uses
(``optimize.max_concave_angle_deg``):

* projected, no proposal turns concave by more than ``CONVEX_NOISE_DEG``;
* unprojected, some do (the guard that the draw can see the defect at all);
* the projection keeps x and the two ends, and gives back a convex surface
  as it was (so B moves what it moved before wherever it was convex);
* the projection acts only with a ceiling at the noise level, and the switch
  ``surface_altering.CONVEX_STEP_B`` moves what ``_step_b`` hands the
  evaluation (rule 7).

Pure geometry, no model: a few thousand polylines, well under a second.
"""
from __future__ import annotations

import math
import random

SEED = 1581
DRAWS = 400


def _arc(n, rng):
    """``n`` points of the lower arc of a circle, left to right: a convex
    (cup-shaped) polyline whose turns are a few degrees at most."""
    r = rng.uniform(5.0, 40.0)
    span = rng.uniform(0.6, 2.4)          # radians of arc
    mid = 1.5 * math.pi + rng.uniform(-0.3, 0.3)
    a0 = mid - 0.5 * span
    return [(r * math.cos(a0 + span * i / (n - 1)),
             r * math.sin(a0 + span * i / (n - 1))) for i in range(n)]


def _proposals(rng):
    """Step B's two moves on a random arc, inside ``_step_b``'s bounds."""
    from ogr_slip2d import surface_altering as sa
    n = rng.randint(8, 25)
    pts = _arc(n, rng)
    pairs = sa._pairs(n)
    j, k = pairs[rng.randrange(len(pairs))]
    x0, xn = pts[0][0], pts[-1][0]
    (xj, yj), (xk, yk) = pts[j], pts[k]
    # (i): ends moved along an arbitrary ground direction, as far as the
    # end reach allows.
    reach0 = sa._END_REACH * (xj - x0)
    reachn = sa._END_REACH * (pts[-1][0] - xk)

    def end(reach):
        ang = rng.uniform(-1.2, 1.2)
        s = rng.uniform(-reach, reach)
        return (s * math.cos(ang), s * math.sin(ang))

    yield pts, sa.stretch_about_pivots(pts, j, k, end(reach0), end(reachn))
    # (ii): the pair slid along its own line, inside the bounds of _step_b.
    length = math.hypot(xk - xj, yk - yj)
    ux = (xk - xj) / length
    cap = sa._CHORD_REACH * math.dist(pts[0], pts[-1])
    lb = [max(-cap, -sa._END_REACH * (xj - x0) / ux),
          max(-cap, -sa._END_REACH * (xk - xj) / (2.0 * ux))]
    ub = [min(cap, sa._END_REACH * (xk - xj) / (2.0 * ux)),
          min(cap, sa._END_REACH * (xn - xk) / ux)]
    tj = rng.uniform(lb[0], ub[0])
    tk = rng.uniform(lb[1], ub[1])
    yield pts, sa.slide_pair(pts, j, k, tj, tk)


def _all():
    rng = random.Random(SEED)
    out = []
    for _ in range(DRAWS):
        out.extend(_proposals(rng))
    return out


def _concave(pts):
    from ogr_slip2d.optimize import max_concave_angle_deg
    return max_concave_angle_deg(pts)


class TestStepB:

    def test_unprojected_proposals_do_turn_concave(self):
        """The guard: without it the next case would pass on any code."""
        worst = max(_concave(q) for _p, q in _all())
        assert worst > 0.01, worst

    def test_projected_proposals_are_convex(self):
        from ogr_slip2d.optimize import CONVEX_NOISE_DEG
        from ogr_slip2d.surface_altering import convex_projection
        worst = max(_concave(convex_projection(q)) for _p, q in _all())
        assert worst <= CONVEX_NOISE_DEG, worst

    def test_the_projection_keeps_x_and_the_ends(self):
        from ogr_slip2d.surface_altering import convex_projection
        for _p, q in _all()[:200]:
            r = convex_projection(q)
            assert [x for x, _y in r] == [x for x, _y in q]
            assert r[0] == q[0] and r[-1] == q[-1]

    def test_a_convex_surface_comes_back_as_it_was(self):
        from ogr_slip2d.surface_altering import convex_projection
        rng = random.Random(SEED + 1)
        for _ in range(100):
            arc = _arc(rng.randint(5, 25), rng)
            back = convex_projection(arc)
            assert max(abs(a[1] - b[1]) for a, b in zip(arc, back)) < 1e-9


class TestTheSwitch:

    def test_the_switch_decides_what_step_b_hands_on(self):
        from ogr_slip2d import surface_altering as sa
        from ogr_slip2d.optimize import CONVEX_NOISE_DEG
        concave = next(q for _p, q in _all() if _concave(q) > 0.01)
        old = sa.CONVEX_STEP_B
        try:
            sa.CONVEX_STEP_B = False
            off = sa._convex_b(concave, CONVEX_NOISE_DEG)
            sa.CONVEX_STEP_B = True
            on = sa._convex_b(concave, CONVEX_NOISE_DEG)
        finally:
            sa.CONVEX_STEP_B = old
        assert off == concave
        assert _concave(on) < 1e-6 < _concave(off)

    def test_a_concave_ceiling_of_degrees_leaves_b_alone(self):
        """The 2 deg of the bank's originals: B's concave turns are what the
        ceiling allows, and the check, not B, decides on them."""
        from ogr_slip2d import surface_altering as sa
        concave = next(q for _p, q in _all() if _concave(q) > 0.01)
        assert sa._convex_b(concave, 2.0) == concave
