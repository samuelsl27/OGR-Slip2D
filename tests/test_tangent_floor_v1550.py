# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D479 (v0.1.550): a circle whose lowest point TOUCHES the floor of the External
Boundary stays inside the model. That holds however the floor and the circle
were drawn.

The invariant
-------------
``leaves_soil_region`` refuses a mass whose lower arc meets a non-ground edge
between its two ground crossings (the reference's -103). A circle tangent to
the floor meets it in a DOUBLE root: the arc touches the edge and stays on the
soil side. Until v0.1.549 that root counted as an exit, or not, depending on
the sign rounding gave the discriminant. On bank problem 77 the published
circle (lowest point exactly y = 127) was refused with the boundary as
originally drawn and accepted with an earlier drawing.

The reference (rule 1)
----------------------
An identity, continuity: the mass of the tangent circle is the limit of the
masses of the same circle raised by epsilon. Those are inside the model and
never in question, so the two factors must agree to O(epsilon). A circle that
really dips under the floor (by 1e-6 R, a chord 2 sqrt(2 R d) far longer than
the tolerance) is still refused: the tangency is a contact and not a licence.

Demo slope (``build_demo_project``): floor y = 0, crest y = 25 up to x = 25,
toe y = 15 from x = 35. Circles centred at x = 25 with ``cy = R`` for
R = 18..24 cut the crest and the toe on either side of the face, and touch the
floor at (25, 0).
"""
from __future__ import annotations

_RADII = (18.0, 19.3, 20.0, 21.7, 23.1, 24.0)


def _demo():
    from ogr_core.project.demo import build_demo_project
    return build_demo_project()


def _search():
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.search import GridSearch
    return GridSearch(method=method_registry()["bishop_simplified"](),
                      num_slices=25, min_area=0.0)


def _circle(cx, cy, r):
    from ogr_slip2d.surface import SlipCircle
    return SlipCircle(centre_x=cx, centre_y=cy, radius=r)


def _chord(p, c):
    from ogr_core.geometry import ground_surface
    chords = c.candidate_chords(ground_surface(p.external_boundary()))
    assert len(chords) == 1, chords
    return chords[0]


class TestTangentToTheFloor:

    def test_the_tangent_arc_does_not_leave_the_soil(self):
        from ogr_slip2d.surface import leaves_soil_region
        p = _demo()
        verts = list(p.external_boundary().polyline.vertices)
        for r in _RADII:
            c = _circle(25.0, r, r)
            xl, xr = _chord(p, c)
            assert not leaves_soil_region(c, verts, xl, xr), r

    def test_a_real_dip_still_leaves(self):
        from ogr_slip2d.surface import leaves_soil_region
        p = _demo()
        verts = list(p.external_boundary().polyline.vertices)
        for r in _RADII:
            c = _circle(25.0, r - 1e-6 * r, r)
            xl, xr = _chord(p, c)
            assert leaves_soil_region(c, verts, xl, xr), r

    def test_the_factor_is_the_limit_of_the_raised_circle(self):
        p = _demo()
        g = _search()
        for r in _RADII:
            touching = g.evaluate_circle(p, _circle(25.0, r, r))
            raised = g.evaluate_circle(p, _circle(25.0, r + 1e-6 * r, r))
            assert touching is not None and raised is not None, r
            assert touching.is_valid and raised.is_valid, r
            assert abs(touching.fos - raised.fos) < 1e-5 * raised.fos, (
                r, touching.fos, raised.fos)

    def test_the_dipped_circle_is_refused_as_minus_103(self):
        p = _demo()
        g = _search()
        r = 20.0
        assert g.evaluate_circle(p, _circle(25.0, r - 1e-6 * r, r)) is None
        assert g._last_refusal == "leaves_external", g._last_refusal
