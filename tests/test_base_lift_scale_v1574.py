# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.574 (D549) — the material of a slice base does not depend on the
units the model is drawn in.

WHAT WAS WRONG

``slicer._base_material`` asks for a base's material first a little ABOVE
its midpoint (the lift of D48r), and that lift was an absolute 0.01 from
v0.1.59 to v0.1.573. A base that passes under a contact by less than 0.01
read the material above it in one set of units and its own in another.
Problem 68 of the verification bank (USACE 2003, a 35 m model) showed it
when the bank moved from feet to metres: its bases 2 and 3 pass up to
1.36 cm under the contact of soils 2 and 3; 0.01 ft does not reach the
contact and 0.01 m crosses it, and Bishop on the SAME surface gave 1.065
in feet and 1.048 in metres (−1.6 %). D447 (v0.1.462) had already made
the probe BELOW the base relative for the same reason; the lift stayed
absolute.

THE CHANGE, AND ITS SIZE

The lift is ``_LIFT_IN_GRID`` cells of ``_model_grid_tol``, 1e-4 of the
model's diagonal, the size of the probe below. Measured on the whole bank
(250 models, 872 surfaces, ``_auditoria/P11c/censo_d549``): that moves
only the two surfaces of problem 68, which then agree in feet and in
metres to 1e-14. A lift of 1 or 10 cells (the band in which a base RUNS
along a contact) also moves surfaces that a person or a search placed on a
contact a few millimetres under it, in models of 100 to 300 m (+16 to
+65 %): within 1e-4 of the diagonal a base is still read on the contact's
upper side, as a drawing is.

INVARIANTS (AGENTS.md, rule 1: the reference is the same model in other
units — scaling every length by k, c by k and keeping γ and φ multiplies
every force by k² and every moment by k³, so F cannot move, Bishop 1955)

1. **Four copies of one model** (metres, feet, 1/50 and 1000×) with a
   surface 2 cm (at full scale) under a contact: every base under the
   contact reads the lower layer, and Bishop gives the same factor to
   1e-9. With the absolute 0.01 the 1/50 copy read the upper layer.
2. **The size of the band:** a base half the lift under a contact reads
   the upper layer and one twice the lift under it the lower, at every
   scale.

Measured cost: about 0.2 s for the file.
"""
from __future__ import annotations

import math

#: (c, φ, γ): a weak upper layer over a stronger lower one.
UPPER, LOWER = (5.0, 25.0, 18.0), (40.0, 30.0, 20.0)
#: metres, feet, 1/50 and 1000×.
SCALES = (1.0, 1.0 / 0.3048, 1.0 / 50.0, 1000.0)


def _polyline(points, closed=False):
    from ogr_core.geometry import Polyline, Vertex
    return Polyline(vertices=[Vertex(x, y) for x, y in points], closed=closed)


def _block(k):
    """A 100 × 30 block, the contact at y = 10 and a face from x = 30 to 50
    down to y = 14, every length times ``k`` and c times ``k``."""
    from ogr_core.geometry import Boundary, BoundaryType
    from ogr_core.materials import Material, MohrCoulomb
    from ogr_core.project import Project
    p = Project("D549 block")
    ext = _polyline([(0, 0), (100 * k, 0), (100 * k, 30 * k), (50 * k, 30 * k),
                     (30 * k, 14 * k), (0, 14 * k)], closed=True)
    ext.ensure_ccw()
    p.add_boundary(Boundary(polyline=ext, btype=BoundaryType.EXTERNAL))
    lo = Material(name="Lower", unit_weight=LOWER[2],
                  strength=MohrCoulomb(cohesion=LOWER[0] * k,
                                       friction_angle=LOWER[1]))
    up = Material(name="Upper", unit_weight=UPPER[2],
                  strength=MohrCoulomb(cohesion=UPPER[0] * k,
                                       friction_angle=UPPER[1]))
    p.materials = [lo, up]
    p.add_boundary(Boundary(polyline=_polyline([(0, 10 * k), (100 * k, 10 * k)]),
                            btype=BoundaryType.MATERIAL))
    p.assign_material_at(70 * k, 20 * k, up.id)
    return p


def _surface(k, y):
    """In at the toe, flat at ``y`` (full scale) from x = 20 to 60, out at
    the crest."""
    from ogr_slip2d.surface import SlipSurface
    return SlipSurface(polyline=_polyline([
        (15 * k, 14 * k), (20 * k, y * k), (60 * k, y * k), (80 * k, 30 * k)]))


def _flat(sl, k, y):
    return [s for s in sl if abs(s.base_y_mid - y * k) <= 1e-9 * max(1.0, k)
            and s.base_x_left >= 20 * k - 1e-9 * k]


def _bishop(p, surface, sl):
    from ogr_slip2d.methods import method_registry
    m = method_registry()["bishop_simplified"]()
    m.tolerance = 1e-12
    return m.compute_fos(p, surface, sl).fos


def _sliced(p, surface):
    from ogr_slip2d.slicer import slice_surface
    sl = slice_surface(p, surface, num_slices=40)
    assert sl is not None
    return sl


class TestTheSameModelInOtherUnits:

    def test_two_centimetres_under_the_contact_at_four_scales(self):
        y = 10.0 - 0.02
        names, Fs = [], []
        for k in SCALES:
            p = _block(k)
            s = _surface(k, y)
            sl = _sliced(p, s)
            flat = _flat(sl, k, y)
            assert len(flat) >= 10, (k, len(flat))            # premise
            names.append({x.material.name for x in flat})
            Fs.append(_bishop(p, s, sl))
        assert all(n == {"Lower"} for n in names), names
        assert all(abs(F / Fs[0] - 1.0) <= 1e-9 for F in Fs), Fs


class TestTheSizeOfTheBand:

    def test_half_the_lift_under_reads_above_and_twice_it_below(self):
        import ogr_slip2d.slicer as S
        for k in SCALES:
            p = _block(k)
            lift = S._LIFT_IN_GRID * S._model_grid_tol(p) / k   # full scale
            for depth, want in ((0.5 * lift, "Upper"), (2.0 * lift, "Lower")):
                y = 10.0 - depth
                flat = _flat(_sliced(p, _surface(k, y)), k, y)
                assert flat, (k, depth)                           # premise
                assert {x.material.name for x in flat} == {want}, (k, depth)
