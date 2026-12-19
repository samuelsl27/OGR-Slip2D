# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.584 (D500) -- the Ordinary method with the water thrusts on the sides
of its slices (``settings.advanced.ordinary_pore_force``, OGR-Core 0.2.32).

WHAT INVARIANT THIS PROTECTS.

1. **The identity (rule 1).** Under a hydrostatic field the water forces on
   the closed boundary of a slice add up to its buoyancy, so the horizontal
   ones cancel: P_h + U_L - U_R = u l sin a. The side-thrust form
   N' = (W + P_v) cos a + (P_h + U_L - U_R) sin a - u l is then
   (W + P_v) cos a - u l cos^2 a, the Turnbull-Hvorslev form, exactly. On a
   slope under still water, with every face wet, the two forms give the
   same factor to rounding, on the circular path and on the general one.
2. **The published case (rule 1).** GEO5's verification manual no. 3 (VM03,
   04/2016) computes Fellenius by hand with the side thrusts on an inclined
   water table: 1.424. With its own tables the side form gives 1.4216 and
   the Turnbull-Hvorslev form 1.4719 (``G5_Problema001.md`` of the bank).
   OGR on the published circle gives 1.4304 and 1.4797: each about 0.5 %
   above the same form from the manual's tables, and not by the form. It
   is not the slicing either (v0.1.587: on the manual's own 1 m slices it
   stays). Slice by slice against the manual's Tables 2 and 3, the manual's
   blocks 19 and 20 weigh more than their chord bases hold (1.4192 m2
   where the chord gives 1.3257, with the chord's own 69.33 deg and
   2.834 m), and its pore pressures stand 0.07 to 0.7 kPa above OGR's,
   as if the water table's height were taken to the arc and not to the
   chord. With those weights and pressures in OGR's slices the residual
   falls to +0.15 % and +0.21 %, the manual's own rounding (1.424 against
   its tables' 1.4216). So the test asks the side form for the manual's
   1.424 to 0.5 %, and the RATIO of the two forms, which that residual
   cancels from, for the tables' ratio to 0.15 % (measured 0.09 %).
3. **Rule 7.** With an inclined water table the option moves the number;
   the default is the form of before, bit for bit.

The models are a few surfaces each: well under a second.
"""
from __future__ import annotations

import math

#: GEO5 VM03 -- all from the manual's text (see ``G5_Problema001.md``)
VM03_EXT = [(0.0, 0.0), (40.0, 0.0), (40.0, 15.0), (25.0, 15.0),
            (10.0, 5.0), (0.0, 5.0)]
VM03_WT = [(0.0, 5.0), (10.0, 5.0), (25.0, 12.0), (40.0, 12.0)]
VM03_CIRCLE = (13.5279, 18.9443, 15.00)
VM03_FELLENIUS = 1.424                   # by hand, side thrusts
VM03_TABLES_SIDE = 1.4216                # the manual's tables, side form
VM03_TABLES_TH = 1.4719                  # the manual's tables, T-H form


def _vm03():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.loads import DistributedLoad, LoadDistribution
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    p = Project("VM03")
    ext = Polyline(vertices=[Vertex(*v) for v in VM03_EXT], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    wt = Boundary(polyline=Polyline(vertices=[Vertex(*v) for v in VM03_WT],
                                    closed=False),
                  btype=BoundaryType.WATER_TABLE)
    p.add_boundary(wt)
    cs = Material(name="CS", unit_weight=18.5, sat_unit_weight=19.5,
                  use_sat_unit_weight=True,
                  strength=MohrCoulomb(cohesion=21.0, friction_angle=27.0),
                  pore_pressure=PorePressureType.WATER_TABLE,
                  water_surface_id=wt.id, auto_hu=True)
    p.materials = [cs]
    p.assign_material_at(*p.resolve_regions()[0].centroid(), cs.id)
    p.settings.groundwater.auto_hu = True
    p.settings.groundwater.pore_fluid_unit_weight = 10.0
    p.add_distributed_load(DistributedLoad(
        start=Vertex(25.0, 15.0), end=Vertex(40.0, 15.0), magnitude_1=20.0,
        distribution=LoadDistribution.CONSTANT, name="f"))
    return p


def _submerged(water_y: float):
    """A 1:1.5 slope; the water table horizontal at ``water_y``."""
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, MohrCoulomb, PorePressureType
    from ogr_core.project import Project
    ext = Polyline(vertices=[Vertex(0, -10), Vertex(60, -10), Vertex(60, 10),
                             Vertex(35, 10), Vertex(20, 0), Vertex(0, 0)],
                   closed=True)
    ext.ensure_ccw()
    p = Project("submerged")
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    wt = Boundary(polyline=Polyline(vertices=[Vertex(0, water_y),
                                              Vertex(60, water_y)],
                                    closed=False),
                  btype=BoundaryType.WATER_TABLE)
    p.add_boundary(wt)
    p.materials = [Material(name="S", unit_weight=19,
                            strength=MohrCoulomb(cohesion=5.0,
                                                 friction_angle=30.0),
                            pore_pressure=PorePressureType.WATER_TABLE,
                            water_surface_id=wt.id)]
    return p


def _circle(p, form, circle, n=25):
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.surface import SlipCircle
    p.settings.advanced.ordinary_pore_force = form
    met = build_method(p, "ordinary_fellenius", n)
    return GridSearch(method=met, num_slices=n, min_area=0.0).evaluate_circle(
        p, SlipCircle(centre_x=circle[0], centre_y=circle[1],
                      radius=circle[2]))


def _polyline(p, form, n=25):
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface
    p.settings.advanced.ordinary_pore_force = form
    surf = SlipSurface(polyline=Polyline(vertices=[
        Vertex(8, 0), Vertex(16, -4), Vertex(28, -3), Vertex(38, 2),
        Vertex(45, 10)]))
    met = build_method(p, "ordinary_fellenius", n)
    return met.compute_fos(p, surf, slice_surface(p, surf, num_slices=n))


TH, SIDES = "turnbull_hvorslev", "side_water_thrusts"
SLOPE_CIRCLE = (22.0, 22.0, 21.0)


class TestTheHydrostaticIdentity:

    def test_the_two_forms_agree_on_a_circle_under_still_water(self):
        p = _submerged(14.0)                # 4 m of water over the crest
        a, b = _circle(p, TH, SLOPE_CIRCLE), _circle(p, SIDES, SLOPE_CIRCLE)
        assert a.is_valid and b.is_valid
        assert abs(b.fos - a.fos) <= 1e-12 * a.fos, (a.fos, b.fos)

    def test_and_on_a_polyline(self):
        p = _submerged(14.0)
        a, b = _polyline(p, TH), _polyline(p, SIDES)
        assert a.fos and b.fos
        assert abs(b.fos - a.fos) <= 1e-12 * a.fos, (a.fos, b.fos)

    def test_a_water_table_through_the_faces_agrees_to_the_integration(self):
        """Below the crest the pressure on a face has a kink where the water
        table crosses it, which the nine-point rule of
        ``interslice_water_thrust`` integrates to about 1e-4: the identity
        holds to that, and no further."""
        p = _submerged(5.0)
        a, b = _circle(p, TH, SLOPE_CIRCLE), _circle(p, SIDES, SLOPE_CIRCLE)
        assert abs(b.fos - a.fos) <= 3e-4 * a.fos, (a.fos, b.fos)


class TestTheVerificationManual:

    def test_the_side_form_gives_the_manuals_fellenius(self):
        r = _circle(_vm03(), SIDES, VM03_CIRCLE, n=20)
        assert r.is_valid
        assert abs(r.fos - VM03_FELLENIUS) <= 0.005 * VM03_FELLENIUS, r.fos

    def test_the_ratio_of_the_forms_is_the_tables(self):
        p = _vm03()
        side = _circle(p, SIDES, VM03_CIRCLE, n=20).fos
        th = _circle(p, TH, VM03_CIRCLE, n=20).fos
        want = VM03_TABLES_SIDE / VM03_TABLES_TH
        assert abs(side / th - want) <= 0.0015 * want, (side, th, want)


class TestTheOptionMovesTheNumber:

    def test_with_an_inclined_water_table(self):
        p = _vm03()
        th = _circle(p, TH, VM03_CIRCLE, n=20).fos
        side = _circle(p, SIDES, VM03_CIRCLE, n=20).fos
        assert side < th * 0.98, (th, side)

    def test_the_default_is_the_form_of_before(self):
        from ogr_core.project.settings import AdvancedSettings
        assert AdvancedSettings().ordinary_pore_force == TH
        from ogr_slip2d.methods.ordinary import OrdinaryFellenius
        assert OrdinaryFellenius().pore_force == TH

    def test_an_unknown_form_is_refused_by_the_analysis(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        p = _vm03()
        p.settings.advanced.ordinary_pore_force = "neither"
        said = " ".join(check_analysis_settings(p))
        assert "Ordinary method 'neither'" in said, said

    def test_and_by_the_method_built_past_the_rule(self):
        from ogr_slip2d.methods.ordinary import OrdinaryFellenius
        try:
            OrdinaryFellenius(pore_force="neither")
        except ValueError:
            return
        raise AssertionError("an unknown form was taken")


def test_the_published_normal_is_the_forms_own():
    """``base_normal_force`` is N' + u l (+ T_N): with the side form, its
    N'. Checked on the submerged slope, where both forms give one N' and so
    one published normal."""
    p = _submerged(14.0)
    a, b = _circle(p, TH, SLOPE_CIRCLE), _circle(p, SIDES, SLOPE_CIRCLE)
    for x, y in zip(a.base_normal_force, b.base_normal_force):
        assert math.isclose(x, y, rel_tol=1e-9, abs_tol=1e-9), (x, y)
