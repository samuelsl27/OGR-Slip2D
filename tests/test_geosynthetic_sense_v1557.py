# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
D480 (v0.1.557): a geosynthetic with no anchored end gives the same factor
of safety whichever of its two ends was drawn first.

The invariant
-------------
``_support_force_angle`` points ``parallel_to_support`` (and so ``bisector``)
from head to tail. For a bolt that is a convention with a meaning: the plate
is at the head and the anchor at the tail. A geosynthetic with
``anchorage == "none"`` has neither, and its capacity already ignores the
order (``Geosynthetic.force_at`` takes the smaller of the bond on either side
of the slip surface). Until v0.1.556 the sense still followed the drawing, and
on bank problem 030 the sheet drawn tail first pushed the mass DOWNHILL:
circle B, 0.8782 against 1.2689 unreinforced and 1.6587 drawn the other way
(reference 1.65875).

The references (rule 1)
-----------------------
An identity: swapping head and tail of such a sheet leaves the segment, its
crossing and its capacity untouched, so the factor must not move at all.
And the sign every tension member must have: a passive sheet crossing the
slip surface cannot LOWER the factor of the unreinforced slope.

What still depends on the order, on purpose: a bolt (the convention of
v0.1.112, with its note) and a sheet anchored at one end.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_supports_all_methods_v164 import _circle, _project  # noqa: E402

# The nail fixture runs from the face (43.5, 8.0) into the slope (54, 8);
# the circle (38, 26) R 20 crosses it once.
_FACE = (43.5, 8.0)
_INSIDE = (54.0, 8.0)


def _sheet(head, tail, anchorage="none", orientation=None):
    from ogr_core.geometry import Vertex
    from ogr_core.support import (ForceApplication, ForceOrientation,
                                  Geosynthetic, SupportInstance)
    p = _project()
    st = Geosynthetic(tensile_capacity=40.0, strip_coverage=100.0,
                      connection_strength=0.0, anchorage=anchorage,
                      adhesion=2.0, friction_angle_interface=25.0)
    p.support_types = [st]
    p.supports = [SupportInstance(
        type_id="geosynthetic", head=Vertex(*head), tail=Vertex(*tail),
        force_application=ForceApplication.PASSIVE,
        orientation=orientation or ForceOrientation.PARALLEL_TO_SUPPORT)]
    return p


def _fos(p, method="bishop_simplified"):
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.search import GridSearch
    g = GridSearch(method=method_registry()[method](), num_slices=25,
                   min_area=0.0)
    r = g.evaluate_circle(p, _circle())
    assert r is not None and r.fos is not None, method
    return r.fos


_METHODS = ("bishop_simplified", "spencer", "janbu_corrected")


class TestTheOrderOfTheEndsDoesNotMatter:

    def test_swapping_the_ends_leaves_the_factor(self):
        from ogr_core.support import ForceOrientation
        for o in (ForceOrientation.PARALLEL_TO_SUPPORT,
                  ForceOrientation.BISECTOR):
            for m in _METHODS:
                a = _fos(_sheet(_FACE, _INSIDE, orientation=o), m)
                b = _fos(_sheet(_INSIDE, _FACE, orientation=o), m)
                assert abs(a - b) < 1e-9 * a, (o, m, a, b)

    def test_the_sheet_raises_the_factor_either_way(self):
        bare = {m: _fos(_project(), m) for m in _METHODS}
        for ends in ((_FACE, _INSIDE), (_INSIDE, _FACE)):
            for m in _METHODS:
                f = _fos(_sheet(*ends), m)
                assert f > bare[m] * 1.01, (ends, m, f, bare[m])

    def test_no_reversed_note_for_a_sheet_with_no_head(self):
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.search import GridSearch
        from ogr_slip2d.support_integration import reversed_support_notes
        p = _sheet(_INSIDE, _FACE)
        g = GridSearch(method=method_registry()["bishop_simplified"](),
                       num_slices=25, min_area=0.0)
        assert reversed_support_notes(p, g.evaluate_circle(p, _circle())) == []


class TestWhatStillFollowsTheDrawing:

    def test_an_anchored_sheet_keeps_its_head(self):
        from ogr_slip2d.support_integration import sense_from_sliding
        from ogr_core.support import Geosynthetic
        for a in ("slope_face", "embedded_end", "both_ends"):
            assert not sense_from_sliding(Geosynthetic(anchorage=a)), a
        assert sense_from_sliding(Geosynthetic(anchorage="none"))

    def test_a_reversed_bolt_still_moves(self):
        # The v0.1.112 convention for bolts is untouched.
        from test_supports_all_methods_v164 import _nail
        from ogr_core.support import ForceOrientation
        o = ForceOrientation.PARALLEL_TO_SUPPORT
        a = _fos(_project(_nail(orientation=o, head=_FACE, tail=_INSIDE)))
        b = _fos(_project(_nail(orientation=o, head=_INSIDE, tail=_FACE)))
        assert abs(a - b) > 1e-3 * a, (a, b)

    def test_the_switch_brings_the_drawing_back(self):
        # Rule 7: off, the sheet drawn tail first pushes the mass downhill.
        from ogr_slip2d import support_integration as si
        old = si.GEOSYNTHETIC_SENSE_FROM_SLIDING
        try:
            si.GEOSYNTHETIC_SENSE_FROM_SLIDING = False
            bare = _fos(_project())
            off = _fos(_sheet(_INSIDE, _FACE))
        finally:
            si.GEOSYNTHETIC_SENSE_FROM_SLIDING = old
        on = _fos(_sheet(_INSIDE, _FACE))
        assert off < bare < on, (off, bare, on)
