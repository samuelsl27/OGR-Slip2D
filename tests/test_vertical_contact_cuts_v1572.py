# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.572 (D541) — a slip surface that crosses a VERTICAL material contact (or
a vertical stretch of the water table) is cut there, like at any other
crossing.

``slicer._surface_crossings`` finds a crossing as a sign change of
``base_y(x) - line_y(x)`` and skipped vertical segments, which have no
``line_y(x)``. Until 0.1.571 a surface through a vertical contact was not
cut there, and a slice straddling it took ONE material for its whole base.
Now ``slicer._vertical_contact_crossings`` gives those crossings to
``_crossing_cuts`` (switch ``slicer.VERTICAL_CONTACT_CUTS``).

The invariants, against two problems of the reference's slope stability
verification manual, each evaluated on the reference's own critical circle
with the factor it reports (rule 1):

* **35-2** (an earth dam with a sand filter chimney, c = 0, between two clay
  fills, c = 118 and 144 kPa): the circle crosses the chimney's vertical
  face at x = 215.2. Bishop, Spencer and Lowe-Karafiath within 0.1 % of the
  reference; with the switch off they are +0.46, +0.66 and +0.73 %, and the
  slices have no boundary on the face;
* **69** (an embankment on a foundation, imperial units, nine slices): three
  vertical contacts between identical materials, which the reference cuts
  at all the same. Bishop, Janbu corrected and Spencer within 0.05 %; with
  the switch off Janbu corrected is -1.09 %;
* the crossing rule itself: strictly between the segment's ends, inside the
  surface, vertical segments only.

The two models are the reference's original files converted by the bank
(``_tools/slide2_a_ogr.py``), written out here.

Cost: about a dozen single-surface evaluations. About 1 s.
"""
from __future__ import annotations

import math

#: (method, reference factor) on each problem's critical circle
_REF35 = {"bishop_simplified": 2.8199, "spencer": 2.80552,
          "lowe_karafiath": 2.82896}
_CIRCLE35 = (295.2347597025, 277.588525269467, 121.292220259799)
_REF69 = {"bishop_simplified": 2.01064, "janbu_corrected": 1.82987,
          "spencer": 2.02574}
_CIRCLE69 = (269.0, 248.0, 280.0)

_EXT35 = [(423.373369734123, 120.824043117571), (423.373369734123, 139.852704531537),
          (423.373369734123, 155.836780119268), (423.373369734123, 166.112257282809),
          (349.161590219658, 166.112257282809), (320.999171326989, 174.865441533233),
          (306.537388652375, 175.626587989792), (258.204588660903, 185.140918696775),
          (219.766692604693, 198.84155491483), (210.63293512599, 198.84155491483),
          (158.874976080004, 182.857479327099), (101.027845381549, 177.529454131188),
          (66.1248058634083, 165.456075681517), (40.5167020851388, 156.597926575826),
          (0.937086344090723, 156.597926575826), (0.937086344090723, 139.852704531537),
          (0.937086344090723, 121.204616345851)]
_MAT35 = [
    [(218.624972919855, 165.456075681517), (218.244399691576, 193.894102947199),
     (215.199813865341, 193.894102947199), (215.199813865341, 165.456075681517)],
    [(215.199813865341, 165.456075681517), (218.624972919855, 165.456075681517)],
    [(225.855864257162, 139.852704531537), (255.921149291227, 155.836780119268),
     (379.607448482003, 155.836780119268)],
    [(204.163190245241, 139.852704531537), (225.855864257162, 139.852704531537)],
    [(204.163190245241, 139.852704531537), (174.097905211176, 156.597926575826),
     (40.5167020851388, 156.597926575826)],
    [(379.607448482003, 155.836780119268), (357.596233236649, 163.265565264575)],
    [(349.161590219658, 166.112257282809), (357.596233236649, 163.265565264575)],
    [(423.373369734123, 155.836780119268), (379.607448482003, 155.836780119268)],
    [(0.937086344090723, 139.852704531537), (204.163190245241, 139.852704531537)],
    [(423.373369734123, 139.852704531537), (225.855864257162, 139.852704531537)],
    [(66.1248058634083, 165.456075681517), (215.199813865341, 165.456075681517)],
    [(218.624972919855, 165.456075681517), (357.596233236649, 163.265565264575)],
]
#: name: (unit weight, c, phi, a point inside each region of it)
_SOILS35 = {
    "Phase I fill": (22.0, 117.79, 8.5, [(209.165, 157.918)]),
    "Sand Filter": (22.0, 0.0, 35.0, [(216.819, 179.396)]),
    "Phase II fill": (22.0, 143.64, 15.0, [(210.78, 175.681)]),
    "Material 4": (25.0, 5.0, 35.0, [(393.224, 161.416)]),
    "Material 5": (20.0, 5.0, 18.0, [(331.925, 147.625), (95.234, 148.002)]),
    "Material 6": (20.0, 100.0, 35.0, [(212.866, 130.433)]),
}

_EXT69 = [(399.394901027482, 0.216950119414933), (195.0, 73.5), (81.0, 112.0),
          (60.0, 112.0), (29.0, 99.5), (0.0, 99.5), (0.0, 0.0), (0.0, -75.0),
          (60.0, -75.0), (81.0, -75.0), (195.0, -75.0), (450.0, -75.0),
          (450.0, 0.0)]
_MAT69 = [
    [(195.0, -75.0), (195.0, 0.105923418594172)],
    [(81.0, 0.0439989584929638), (195.0, 0.105923418594172)],
    [(81.0, -75.0), (81.0, 0.0439989584929638)],
    [(60.0, 0.0325918211058991), (81.0, 0.0439989584929638)],
    [(60.0, -75.0), (60.0, 0.0325918211058991)],
    [(0.0, 0.0), (60.0, 0.0325918211058991)],
    [(60.0, 112.0), (60.0, 0.0325918211058991)],
    [(81.0, 112.0), (81.0, 0.0439989584929638)],
    [(195.0, 73.5), (195.0, 0.105923418594172)],
    [(399.394901027482, 0.216950119414933), (195.0, 0.105923418594172)],
]
_WT69 = [(0.0, 99.5), (38.0, 99.5), (121.0, 69.0), (179.0, 23.0),
         (337.244897959184, 22.5), (450.0, 22.5)]
#: ft, pcf, psf: the factor is dimensionless and the water weighs 62.4
_SOILS69 = {
    "Embankment": (130.0, 0.0, 34.0, [(134.047, 47.079), (30.617, 51.453)]),
    "e2": (130.0, 0.0, 34.0, [(263.132, 24.608), (70.5, 56.019)]),
    "Foundation": (125.0, 0.0, 35.0, [(30.002, -37.492), (138.008, -37.463)]),
    "f2": (125.0, 0.0, 35.0, [(70.5, -37.481), (322.503, -37.425)]),
}


def _model(ext, contacts, soils, num_slices, water=None, gamma_w=9.81):
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex
    from ogr_core.materials import Material, PorePressureType
    from ogr_core.materials.builtin_models import MohrCoulomb
    from ogr_core.project import Project
    from ogr_core.project.units import FailureDirection

    p = Project("vertical contacts")
    p.add_boundary(Boundary(polyline=Polyline(
        [Vertex(x, y) for x, y in ext], closed=True),
        btype=BoundaryType.EXTERNAL))
    for line in contacts:
        p.add_boundary(Boundary(polyline=Polyline(
            [Vertex(x, y) for x, y in line]), btype=BoundaryType.MATERIAL))
    if water:
        p.add_boundary(Boundary(polyline=Polyline(
            [Vertex(x, y) for x, y in water]),
            btype=BoundaryType.WATER_TABLE))
    pp = PorePressureType.WATER_TABLE if water else PorePressureType.NONE
    mats = []
    for name, (g, c, phi, _pts) in soils.items():
        mats.append(Material(name=name, unit_weight=g, sat_unit_weight=g,
                             strength=MohrCoulomb(cohesion=c,
                                                  friction_angle=phi),
                             pore_pressure=pp))
    p.materials = mats
    for m, (_g, _c, _phi, pts) in zip(mats, soils.values()):
        for x, y in pts:
            p.assign_material_at(x, y, m.id)
    s = p.settings
    s.units.failure_direction = FailureDirection.LEFT_TO_RIGHT
    s.groundwater.pore_fluid_unit_weight = gamma_w
    s.methods.num_slices = num_slices
    return p


def _p35():
    return _model(_EXT35, _MAT35, _SOILS35, 25)


def _p69():
    return _model(_EXT69, _MAT69, _SOILS69, 9, water=_WT69, gamma_w=62.4)


def _evaluate(p, circle, methods, cut=True):
    """{method: (factor, slice boundaries)} on ``circle``, with the switch."""
    from ogr_slip2d import slicer
    from ogr_slip2d.analysis_runner import evaluate_surfaces
    from ogr_slip2d.surface import SlipCircle
    saved = slicer.VERTICAL_CONTACT_CUTS
    slicer.VERTICAL_CONTACT_CUTS = cut
    try:
        out = {}
        for mid in methods:
            r = evaluate_surfaces(p, SlipCircle(*circle), [mid],
                                  allow_unconfigured=True).results[mid]
            assert r is not None and r.is_valid, mid
            sl = list(r.slices)
            out[mid] = (r.fos, [s.base_x_left for s in sl]
                        + [sl[-1].base_x_right])
        return out
    finally:
        slicer.VERTICAL_CONTACT_CUTS = saved


def _off(fos, ref):
    return abs(fos - ref) / ref


class TestTheChimney:
    """Problem 35-2: the base takes the sand of the filter, not the clay."""

    def test_within_a_tenth_of_a_percent_of_the_reference(self):
        out = _evaluate(_p35(), _CIRCLE35, _REF35)
        for mid, ref in _REF35.items():
            assert _off(out[mid][0], ref) < 0.001, (mid, out[mid][0], ref)

    def test_the_face_is_a_slice_boundary(self):
        on = _evaluate(_p35(), _CIRCLE35, ["bishop_simplified"])
        off = _evaluate(_p35(), _CIRCLE35, ["bishop_simplified"], cut=False)
        face = 215.199813865341
        assert any(abs(x - face) < 1e-6 for x in on["bishop_simplified"][1])
        assert not any(abs(x - face) < 1e-6
                       for x in off["bishop_simplified"][1])

    def test_without_the_cut_it_is_not(self):
        """Rule 7 for the switch, and what 0.1.571 computed."""
        out = _evaluate(_p35(), _CIRCLE35, _REF35, cut=False)
        for mid, ref in _REF35.items():
            assert _off(out[mid][0], ref) > 0.004, (mid, out[mid][0], ref)


class TestTheEmbankment:
    """Problem 69: nine slices, cut where the reference cuts them."""

    def test_within_five_hundredths_of_a_percent(self):
        out = _evaluate(_p69(), _CIRCLE69, _REF69)
        for mid, ref in _REF69.items():
            assert _off(out[mid][0], ref) < 0.0005, (mid, out[mid][0], ref)
        bounds = out["bishop_simplified"][1]
        for x in (60.0, 81.0, 195.0):
            assert any(abs(b - x) < 1e-9 for b in bounds), (x, bounds)

    def test_janbu_corrected_without_the_cut(self):
        out = _evaluate(_p69(), _CIRCLE69, ["janbu_corrected"], cut=False)
        assert _off(out["janbu_corrected"][0], _REF69["janbu_corrected"]) \
            > 0.01, out


class TestTheRule:

    class _Line:
        """A surface whose base is the line y = 2 x / 10 + 1."""

        def base_y_at(self, x):
            return 0.2 * x + 1.0

    @staticmethod
    def _poly(pts):
        from ogr_core.geometry import Polyline, Vertex
        return Polyline([Vertex(x, y) for x, y in pts])

    def test_strictly_between_the_ends_and_inside_the_surface(self):
        from ogr_slip2d.slicer import _vertical_contact_crossings as f
        s = self._Line()
        # the base is at y = 2 on x = 5
        assert f(s, self._poly([(5, 0), (5, 4)]), 0, 10, 1e-9) == [5]
        assert f(s, self._poly([(5, 4), (5, 0)]), 0, 10, 1e-9) == [5]
        assert f(s, self._poly([(5, 2), (5, 4)]), 0, 10, 1e-9) == []
        assert f(s, self._poly([(5, 3), (5, 4)]), 0, 10, 1e-9) == []
        assert f(s, self._poly([(5, 0), (5, 4)]), 5, 10, 1e-9) == []
        assert f(s, self._poly([(5, 0), (5, 4)]), 0, 4, 1e-9) == []

    def test_only_vertical_segments(self):
        from ogr_slip2d.slicer import _vertical_contact_crossings as f
        s = self._Line()
        assert f(s, self._poly([(4, 0), (6, 4)]), 0, 10, 1e-9) == []
        assert f(s, self._poly([(2, 0), (2, 3), (7, 3), (7, 0)]), 0, 10,
                 1e-9) == [2, 7]
