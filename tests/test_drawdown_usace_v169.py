# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
The Corps of Engineers' own Appendix G example, on a FIXED slip surface.

What this settles that Pilarcitos could not
-------------------------------------------
The Pilarcitos case in ``test_rapid_drawdown_v168`` compares minima: our
search against the published critical value. That is the honest thing to
do there, but it leaves a gap — a composite envelope that is slightly
wrong can be masked by a search that lands on a slightly different
circle. In particular the ``min(R, effective)`` rule the Corps two-stage
procedure applies could not be told apart from its neighbours by ±3 %
agreement on a searched minimum.

This case closes that gap. **One circle, given: centre (169.5, 210),
radius 210 ft.** No search, no grid, no room to compensate. And the SAME
circle carries two published numbers by two procedures:

    Army Corps of Engineers, 2 stage ..... 1.35   (referee)
    Duncan, Wright and Wong, 3 stage ..... 1.44   (referee)

Reproducing both from one geometry is a much stronger statement than
either alone, and their ratio is nearly insensitive to anything about
the model except the composite envelope itself.

Where the geometry comes from
-----------------------------
Verification problems #95 and #96 of the reference documentation, which
share one figure — that is how it is known they share a geometry. The
figure is a raster image inside the PDF, but every vertex carries its
coordinate pair as a printed label, so nothing here is digitised by eye:
the numbers below are read off the drawing, not measured on it.

One discrepancy, reported rather than smoothed over: the prose of both
problems says the initial water level is at **elevation 110 ft**, while
the figure labels the initial water table's two ends **(0, 103)** and
**(380, 103)**. 110 is the crest elevation, so the prose looks like it
picked up the wrong number from the drawing. The figure is taken as
authoritative, as the appendix's own text (G-4) says, and
``test_the_prose_elevation_is_not_the_appendixs`` shows why:
at 110 the reservoir stands level with the crest and the answers move
away from the Corps' published value (v0.1.589).

A detail worth noticing, because it says the geometry was read right:
the given circle is tangent to the foundation at x = 169.5 and daylights
on the upstream face at exactly (72, 24) — the point where the final
reservoir level meets the slope.

v0.1.589 (D544) -- the two referee values belong to two different
procedures of slices, and the file now asks each of its own. The 1.35 is
the Corps' 1970 procedure with the Modified Swedish method and total side
forces at the embankment's 19.4 degrees (EM 1110-2-1902, 2003, G-5 and
G-8, example 1); the 1.44 is the improved procedure with Simplified Bishop
(G-6, example 2). Until v0.1.588 both were asked of Bishop, which the Corps
procedure only reached because it read the R envelope alone and capped it
with the drained strength after the drawdown, which is not the source's
procedure (see ``rapid_drawdown.CORPS_1970_COMPOSITE``). With the source's
composite envelope Bishop gives 1.22, below 1.35, which is what G-8 says
of the 1970 procedure: it "under-estimates undrained shear strength", and
the Modified Swedish method with inclined total side forces compensates.

References:
    Corps of Engineers (1970). *Engineering and Design — Stability of
        Earth and Rock-Fill Dams*, EM 1110-2-1902, Appendix G.
    Corps of Engineers (2003). *Slope Stability*, EM 1110-2-1902,
        Appendix G: Procedures and Examples for Rapid Drawdown.
"""
from __future__ import annotations

import math

GAMMA_W = 62.4          # pcf

# Referee values, both on the circle below.
PUBLISHED = {"corps_2": 1.35, "duncan_wright": 1.44}

# The one slip surface the problem gives.
CIRCLE = dict(centre_x=169.5, centre_y=210.0, radius=210.0)

INITIAL_Y = 103.0       # from the figure; the prose says 110 — see above
FINAL_Y = 24.0


# ======================================================================
def _appendix_g(initial_y=INITIAL_Y, final_y=FINAL_Y, undrained=True,
                procedure="duncan_wright"):
    """The Appendix G slope, vertex by labelled vertex."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.materials.drawdown_envelopes import REnvelope
    from ogr_core.project import Project

    ext = Polyline(vertices=[
        Vertex(0, 0), Vertex(380, 0), Vertex(380, 110),
        Vertex(350, 110), Vertex(330, 110), Vertex(312, 110),
        Vertex(296, 104), Vertex(268, 92), Vertex(246, 84),
        Vertex(222, 74), Vertex(201, 67), Vertex(170, 57),
        Vertex(135, 45), Vertex(105, 35),
    ], closed=True)
    ext.ensure_ccw()
    p = Project("EM 1110-2-1902 Appendix G")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    p.add_boundary(Boundary(
        polyline=Polyline(vertices=[Vertex(-5, initial_y),
                                    Vertex(385, initial_y)], closed=False),
        btype=BoundaryType.WATER_TABLE))
    p.add_boundary(Boundary(
        polyline=Polyline(vertices=[Vertex(-5, final_y),
                                    Vertex(385, final_y)], closed=False),
        btype=BoundaryType.DRAWDOWN))
    m = Material(
        name="Embankment", unit_weight=135.0, sat_unit_weight=135.0,
        strength=MohrCoulomb(cohesion=0.0, friction_angle=30.0),
        pore_pressure=PorePressureType.WATER_TABLE,
    )
    m.undrained_behaviour = undrained
    m.drawdown_envelope = REnvelope(c_r=1200.0, phi_r_deg=16.0)
    p.materials = [m]
    p.settings.groundwater.pore_fluid_unit_weight = GAMMA_W
    p.settings.groundwater.set_advanced_option("rapid_drawdown")
    p.settings.groundwater.rapid_drawdown_method = procedure
    return p


def _circle(**kw):
    from ogr_slip2d.surface import SlipCircle
    return SlipCircle(**{**CIRCLE, **kw})


def _run(project, procedure, surface=None, n=50, method=None):
    from ogr_slip2d.methods.bishop import BishopSimplified
    from ogr_slip2d.rapid_drawdown import rapid_drawdown_fos
    return rapid_drawdown_fos(project, surface or _circle(),
                              method or BishopSimplified(), num_slices=n,
                              procedure=procedure)


#: The interslice inclination of the appendix's first example (G-5): the
#: average embankment slope, 2.84:1.
EM_ANGLE = 19.4


def _corps1():
    """The method of the appendix's first example: the Modified Swedish
    method with TOTAL side forces at 19.4 degrees (G-5a)."""
    from ogr_slip2d.methods import CorpsOfEngineers1
    return CorpsOfEngineers1(interslice_angle_deg=EM_ANGLE,
                             interslice_forces="total")


def _referee_run(project, procedure, **kw):
    """Each referee value with the method it was published with."""
    method = _corps1() if procedure == "corps_2" else None
    return _run(project, procedure, method=method, **kw)


# ======================================================================
class TestTheGivenCircle:
    """Rule 1, with the surface handed to us so the search cannot help."""

    def test_the_corps_two_stage_reproduces_its_referee_value(self):
        """With the Modified Swedish method at 19.4 degrees, as published:
        1.3358 against 1.35."""
        r = _referee_run(_appendix_g(), "corps_2")
        assert math.isclose(r.fos, PUBLISHED["corps_2"], rel_tol=0.015), (
            f"Corps 2-stage: {r.fos:.4f} vs referee {PUBLISHED['corps_2']}")

    def test_with_bishop_the_corps_procedure_falls_below_its_referee(self):
        """G-8: the 1970 procedure under-estimates the undrained strength,
        and only the Modified Swedish method's inclined total side forces,
        which over-estimate the factor "as compared with ... Simplified
        Bishop", bring it back to 1.35. Bishop with the same procedure:
        1.2200."""
        r = _run(_appendix_g(), "corps_2")
        assert r.fos < 0.95 * PUBLISHED["corps_2"], r.fos

    def test_duncan_wright_wong_reproduces_its_referee_value(self):
        r = _run(_appendix_g(), "duncan_wright")
        assert math.isclose(r.fos, PUBLISHED["duncan_wright"],
                            rel_tol=0.03), (
            f"DWW 3-stage: {r.fos:.4f} vs referee "
            f"{PUBLISHED['duncan_wright']}")

    def test_the_gap_between_the_two_procedures_is_the_published_one(self):
        """The ratio of the two published examples, each with its method.

        The slicing, the unit weights and the ponded load are common to
        both runs and cancel here; what is left is the two procedures and
        the two methods the appendix published them with. v0.1.589: until
        then both runs were Bishop, which the source never paired with the
        1970 procedure.
        """
        corps = _referee_run(_appendix_g(), "corps_2").fos
        dww = _referee_run(_appendix_g(), "duncan_wright").fos
        published = PUBLISHED["corps_2"] / PUBLISHED["duncan_wright"]
        assert math.isclose(corps / dww, published, rel_tol=0.02), (
            f"ratio {corps / dww:.4f} vs published {published:.4f}")


# ======================================================================
class TestTheGeometryIsTheOneOnTheDrawing:
    """Independent checks that the vertices were read correctly."""

    def test_the_circle_is_tangent_to_the_foundation(self):
        """centre_y == radius, so the lowest point sits on y = 0."""
        assert math.isclose(CIRCLE["centre_y"], CIRCLE["radius"])

    def test_the_circle_daylights_where_the_final_level_meets_the_slope(self):
        """The upstream face is 3:1 from the toe, so y = x/3 there.

        Solving the circle against that line gives x = 72, y = 24 — the
        final reservoir elevation exactly. A misread vertex on the face
        would break this coincidence, so it is a check on the drawing
        having been transcribed and not approximated.
        """
        cx, cy, r = CIRCLE["centre_x"], CIRCLE["centre_y"], CIRCLE["radius"]
        # (x - cx)^2 + (x/3 - cy)^2 = r^2
        a = 1.0 + 1.0 / 9.0
        b = -2.0 * cx - 2.0 * cy / 3.0
        c = cx * cx + cy * cy - r * r
        x = (-b - math.sqrt(b * b - 4 * a * c)) / (2 * a)
        assert math.isclose(x, 72.0, abs_tol=0.05)
        assert math.isclose(x / 3.0, FINAL_Y, abs_tol=0.02)

    def test_the_prose_elevation_is_not_the_appendixs(self):
        """Rule 6: the 103/110 discrepancy is reported AND measured.

        The appendix itself settles it: "Drawdown is from a maximum pool
        level of 103 feet to a minimum pool of 24 feet" (EM 1110-2-1902,
        2003, G-4). Until v0.1.588 the two levels gave the same verdict
        within 0.5 %, because Bishop was asked for both referee values.
        Each with its own method (v0.1.589), the improved procedure still
        barely moves, but the Corps' example does, and only 103 ft
        reproduces it:

            Corps 2-stage, Corps #1 at 19.4 ... 1.3358 at 103, 1.3004 at 110
            DWW 3-stage, Bishop ............... 1.4301 at 103, 1.4210 at 110
        """
        published = PUBLISHED["corps_2"]
        at_103 = _referee_run(_appendix_g(initial_y=INITIAL_Y),
                              "corps_2").fos
        at_110 = _referee_run(_appendix_g(initial_y=110.0), "corps_2").fos
        assert abs(at_103 / published - 1.0) < 0.015, at_103
        assert abs(at_110 / published - 1.0) > 0.03, at_110


# ======================================================================
class TestTheOrderingHoldsHereToo:
    """Structural facts, independent of any published number."""

    def test_the_corps_is_the_most_conservative(self):
        corps = _run(_appendix_g(), "corps_2").fos
        lk = _run(_appendix_g(), "lowe_karafiath").fos
        dww = _run(_appendix_g(), "duncan_wright").fos
        assert corps < dww <= lk

    def test_stage_one_stands_well_above_unity(self):
        """The procedure assumes the slope stood up with the reservoir
        full; on this case it does, by a wide margin."""
        r = _run(_appendix_g(), "duncan_wright")
        assert r.fos_stage1 > 1.5
        assert r.fos_stage1 > r.fos_stage2
