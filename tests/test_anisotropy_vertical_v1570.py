# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.570 (D488) -- the bedding of an Anisotropic Linear or Snowden material
with an anisotropic surface is read on the segment of the surface straight
above or below the point, not at its closest point; the slicer
(``slicer.BEDDING_ON_VERTICAL``) and the supports (OGR-Core 0.2.28,
``bedding_angle_at``) read the same rule.

THE REFERENCE. Problem 105 of the reference's slope stability verification
manual, the MMO group (``_anisotropic_105.py``, converted from the
reference's own input file): a folded anisotropic layer whose bedding a
three-segment anisotropic surface gives. Over the critical surface the
reference publishes, each method's factor is compared with the reference's,
through the door the verification bank uses (a Grid Search evaluator with
no area filter; the reference's polyline is the bases of ITS slices, and
when the model's mandatory cuts outnumber them it is sliced on those bases).

| reading                   | Bishop  | Janbu   | GLE     |
|---------------------------|---------|---------|---------|
| vertical (this version)   | +0.00 % | +0.02 % | +0.07 % |
| closest (until 0.1.569)   | +1.40 % | +1.63 % | +0.76 % |

Spencer stays at +1.55 % with either reading; that is D489, not pinned here.

WHAT IS PINNED:

* the three methods within 0.1 % of the reference on 105 MMO;
* the switch moves the number (rule 7): with the closest-point reading,
  Bishop is more than 1 % above the reference;
* a support on a FOLD reads the vertical: on a surface whose closest
  segment and vertical segment differ by 83 degrees, the soil a support
  reads at a point is the material at the angle of the segment below it,
  by Mercer's linear transition written out by hand. Until this test no
  surface in the suite had a fold that reached a support or a slice, so a
  mutant of ``bedding_angle_at`` back to the closest point survived.

Cost: six evaluations of one surface and two strength readings, under a
second.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

_METHODS = ("bishop_simplified", "janbu_simplified", "gle_morgenstern_price")


def _deltas() -> dict:
    """Percent difference from the reference, per method, over its own
    critical surface of 105 MMO."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_core.project import Project
    from ogr_slip2d.analysis_runner import build_method
    from ogr_slip2d.search import GridSearch
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.surface import SlipSurface

    from _anisotropic_105 import MODEL, REFERENCE
    out = {}
    for mid in _METHODS:
        p = Project.from_dict(MODEL)
        ns = p.settings.methods.num_slices
        met = build_method(p, mid, ns)
        ref = REFERENCE[mid]
        pts = [q for i, q in enumerate(ref["polyline"])
               if i == 0 or abs(q[0] - ref["polyline"][i - 1][0]) > 1e-9]
        sup = SlipSurface(polyline=Polyline([Vertex(x, y) for x, y in pts]))
        r = GridSearch(method=met, num_slices=ns, min_area=0.0) \
            .evaluate_surface(p, sup)
        if r is None:
            sl = slice_surface(p, sup, num_slices=len(pts) - 1,
                               cuts=[q[0] for q in pts])
            r = met.compute_fos(p, sup, sl)
        out[mid] = (r.fos - ref["fos"]) / ref["fos"] * 100.0
    return out


class TestTheReferenceProblem105:

    def test_three_methods_within_a_tenth_of_a_percent(self):
        d = _deltas()
        for mid in _METHODS:
            assert abs(d[mid]) <= 0.1, (mid, d[mid])

    def test_the_closest_point_reading_is_what_moved_it(self):
        from ogr_slip2d import slicer
        old = slicer.BEDDING_ON_VERTICAL
        slicer.BEDDING_ON_VERTICAL = False
        try:
            d = _deltas()
        finally:
            slicer.BEDDING_ON_VERTICAL = old
        assert d["bishop_simplified"] > 1.0, d
        assert d["janbu_simplified"] > 1.0, d


# ----------------------------------------------------------------------
# A support on a fold

#: Flat from (20, -6) to (50, -6), then up to (52, 10): at (45, 4) the
#: segment straight below is the flat one (0 degrees, 10 m away) and the
#: closest is the steep one (about 83 degrees, 6.2 m away).
_FOLD = ((20.0, -6.0), (50.0, -6.0), (52.0, 10.0))
_POINT = (45.0, 4.0)


def _fold_model():
    from ogr_core.geometry import Boundary, BoundaryType, Polyline, Vertex

    from test_support_bedding_v1231 import _al, _project
    p = _project(None)
    mat = p.materials[0]
    mat.strength = _al(bedding=60.0)   # dead once the surface is linked
    b = Boundary(polyline=Polyline(vertices=[Vertex(x, y) for x, y in _FOLD],
                                   closed=False),
                 btype=BoundaryType.ANISOTROPIC_SURFACE)
    p.add_boundary(b)
    mat.anisotropic_surface_id = b.id
    return p


class TestASupportReadsTheVerticalOnAFold:

    def test_the_fold_separates_the_two_readings(self):
        from ogr_core.geometry import Polyline, Vertex
        from ogr_core.geometry.anisotropic_surface import (
            anisotropy_angle_at, bedding_angle_on_vertical)
        pl = Polyline(vertices=[Vertex(x, y) for x, y in _FOLD], closed=False)
        assert bedding_angle_on_vertical(pl, *_POINT) == 0.0
        assert abs(anisotropy_angle_at(pl, *_POINT)
                   - math.degrees(math.atan2(16.0, 2.0))) < 1e-9

    def test_the_soil_along_a_support_is_the_flat_bedding(self):
        from test_support_bedding_v1231 import _al_by_hand, _tau
        tau = _tau(_fold_model(), *_POINT, 0.0)
        assert abs(tau - _al_by_hand(0.0)) <= 1e-9 * tau
        # and not the steep segment's: 83 degrees from a horizontal axis is
        # the rock mass of ``_al`` (B = 80)
        steep = math.degrees(math.atan2(16.0, 2.0))
        assert abs(tau - _al_by_hand(steep)) > 1.0
