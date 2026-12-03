# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.536 (D465) — Lowe-Karafiath inclines the force on an interior boundary
from the AVERAGE OF THE SLOPES of the two slices that meet there, not from the
average of their angles; Corps of Engineers #2 keeps the angles.

THE INVARIANT. Lowe and Karafiath (1960) incline the interslice force at the
average of "the inclinations of the slope (ground surface) and shear surface
at each vertical interslice boundary" (USACE 2003, EM 1110-2-1902 Sec. C-4a).
Since v0.1.223 (D222) a boundary took the average of the ANGLES of its two
slices; since this version it takes alpha_k = atan((tan a_a + tan a_b)/2) for
the base chords, beta_k likewise for the tops, and theta_k = (alpha_k +
beta_k)/2. The two agree wherever the slopes are close; where one side is
steep the tangent counts it for more than the angle does.

THE REFERENCE IS EXTERNAL: the inclinations the reference program publishes
for Ej_2 (its Interslice Data table for Lowe-Karafiath, the circle and the 25
slices of ``test_slide_validation_ej2_piezo_v194``). Contacts 2 to 25:

* with the average of the slopes, every one within 4e-4 deg, the rounding of a
  four-decimal table;
* with the average of the angles (D222), contact 24 misses by 1.749 deg,
  contact 25 by 0.246 and contact 23 by 0.082 (rule 7);
* the chord over the two slices -- the slopes weighted by their widths --
  agrees where the widths are equal and misses contact 20, where the slices
  change from 1.047 to 1.0152 wide, by 0.012 deg. That is why it is the plain
  average, and the case is kept so that nobody "simplifies" one into the
  other.

The factor barely moves (0.706731 -> 0.706737; the table publishes 0.703504),
and that is asserted too: the gap of sigma' near the crest (D201) is not in
the angle. The free ends keep their end slice's own inclination; the
reference publishes 0 there, where no force acts.

NOT CORPS #2 (decision of the owner, 2026-12-03). Next to a dry vertical face
of the ground inside a slice (the slicer cuts only wet ones, D468; D474) the
slice's top chord reads about 79 deg; the average of the tangents carried
Corps #2's boundaries to about 70 deg and its factor from 2.310 to 4.796 on
the circle of ``_step`` below, while Lowe-Karafiath moves +1.2 %. Corps #2 has
no published inclinations to settle it, so it keeps D222: asserted bit for
bit on that circle and on Ej_2.

Cost: five solves of 25 to 37 slices, well under a second.
"""
from __future__ import annotations

import contextlib
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

#: The reference's inclinations (deg) at contacts 2..25 of Ej_2 under
#: Lowe-Karafiath, as its report prints them.
PUBLISHED = [27.0506, 28.0533, 29.0630, 30.0810, 31.1090, 32.1486, 33.2018,
             34.2703, 35.3566, 36.4633, 37.5933, 38.7499, 39.9375, 41.1607,
             42.4255, 43.7395, 45.1120, 46.5556, 48.0735, 49.6756, 51.4066,
             52.6433, 45.2528, 35.9288]

#: The rounding of the published table, with room for the last digit.
TABLE = 1e-3

_CACHE: dict = {}


@contextlib.contextmanager
def _rule(on):
    """``THETA_FROM_SLOPE_AVERAGE`` as asked, put back by hand: the runner
    has no ``monkeypatch`` and does not run ``teardown_method``."""
    from ogr_slip2d.methods import modified_swedish as ms
    keep = ms.THETA_FROM_SLOPE_AVERAGE
    ms.THETA_FROM_SLOPE_AVERAGE = on
    try:
        yield
    finally:
        ms.THETA_FROM_SLOPE_AVERAGE = keep


def _solve(method_id="lowe_karafiath", on=True):
    key = (method_id, on)
    if key not in _CACHE:
        import test_slide_validation_ej2_piezo_v194 as ej2
        from ogr_slip2d.methods import get_method
        from ogr_slip2d.search import GridSearch
        from ogr_slip2d.surface import SlipCircle
        m = get_method(method_id)(tolerance=0.005, max_iterations=50,
                                  initial_fos=1.0, iterate_steffensen=True)
        gs = GridSearch(method=m, num_slices=ej2.NUM_SLICES, min_area=0.0,
                        check_m_alpha=False)
        cx, cy, r = ej2.SMALL
        with _rule(on):
            _CACHE[key] = gs.evaluate_circle(
                ej2._project(), SlipCircle(centre_x=cx, centre_y=cy, radius=r))
    return _CACHE[key]


def _contacts(res):
    """Inclinations (deg) of contacts 2..25, from the published ratios."""
    ang = [math.degrees(math.atan(t)) for t in res.details["boundary_ratios"]]
    assert len(ang) == len(PUBLISHED) + 2, len(ang)
    return ang[1:-1]


# ======================================================================
class TestThePublishedInclinations:

    def test_every_contact_within_the_table(self):
        got = _contacts(_solve())
        worst = max(range(len(got)), key=lambda k: abs(got[k] - PUBLISHED[k]))
        assert abs(got[worst] - PUBLISHED[worst]) < TABLE, (
            "contact %d: %.4f against the published %.4f"
            % (worst + 2, got[worst], PUBLISHED[worst]))

    def test_the_average_of_the_angles_missed_contact_24(self):
        """Rule 7: the switch off is D222's rule, 1.749 deg off at 24."""
        got = _contacts(_solve(on=False))
        assert abs(got[22] - PUBLISHED[22]) > 1.7, got[22]
        assert abs(got[23] - PUBLISHED[23]) > 0.2, got[23]

    def test_the_width_weighted_chord_misses_contact_20(self):
        """The path that came close: the same slopes weighted by the slice
        widths, computed here from the slices, misses where they change."""
        res = _solve()
        s = list(res.slices)
        a, b = s[18], s[19]                       # contact 20 sits between
        assert abs(a.width - b.width) > 0.02, (a.width, b.width)
        w = a.width + b.width
        alpha = math.atan2(a.base_y_right - a.base_y_left
                           + b.base_y_right - b.base_y_left, w)
        beta = math.atan2(a.top_y_right - a.top_y_left
                          + b.top_y_right - b.top_y_left, w)
        chord = math.degrees(0.5 * (alpha + beta))
        assert abs(chord - PUBLISHED[18]) > 0.01, chord
        assert abs(_contacts(res)[18] - PUBLISHED[18]) < TABLE


def _step(method_id, on):
    """A slope with a dry vertical 3 m step at x = 26 and the circle of the
    adversarial review whose slice 10 spans the step (37 slices)."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipCircle
    ext = Polyline(vertices=[
        Vertex(0, -10.0), Vertex(70, -10.0), Vertex(70, 15), Vertex(40, 15),
        Vertex(26, 9), Vertex(26, 6), Vertex(20, 6), Vertex(10, 0),
        Vertex(0, 0)], closed=True)
    ext.ensure_ccw()
    p = Project("step")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.materials = [Material(name="S", unit_weight=18, strength=MohrCoulomb(
        cohesion=8, friction_angle=28))]
    c = SlipCircle(centre_x=28, centre_y=16, radius=13)
    sl = slice_surface(p, c, num_slices=37)
    with _rule(on):
        return method_registry()[method_id]().compute_fos(p, c, sl)


class TestWhatTheRuleIs:

    def test_corps_two_keeps_the_average_of_the_angles(self):
        """On Ej_2 and on the dry step, bit for bit with the switch off."""
        for on, off in ((_solve("corps_engineers_2"),
                         _solve("corps_engineers_2", on=False)),
                        (_step("corps_engineers_2", True),
                         _step("corps_engineers_2", False))):
            assert on.fos == off.fos
            assert on.details["boundary_ratios"] ==                 off.details["boundary_ratios"]

    def test_the_dry_step_moves_lowe_karafiath_little(self):
        """The case that kept Corps #2 out: the step sits inside a slice and
        Lowe-Karafiath, which takes half of its inclination from the base,
        moves by about 1 %."""
        on, off = _step("lowe_karafiath", True), _step("lowe_karafiath", False)
        assert on.converged and off.converged
        assert 0.0 < abs(on.fos / off.fos - 1.0) < 0.03, (on.fos, off.fos)

    def test_the_factor_is_not_where_the_gap_is(self):
        """The factor moves by 1e-5 relative: what D201 measured near the
        crest is not in the angle."""
        on, off = _solve().fos, _solve(on=False).fos
        assert on != off
        assert abs(on / off - 1.0) < 1e-4, (on, off)
