# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.584 (D500) -- «force at the head» of an end-anchored support
(``SupportInstance.force_at_head``, OGR-Core 0.2.32).

WHAT INVARIANT THIS PROTECTS.

1. **Where the force goes.** With the option on, the effect of the support
   is given to the slice under its head (``SupportEffect.slice_index``), and
   everything else -- magnitude, direction, crossing point -- is what it was
   at the crossing. Off, nothing changes.
2. **The published case (rule 1).** GEO5's verification manual no. 3 (VM03)
   anchors its slope with 200 kN every 2 m, horizontal, head at (16; 9),
   and computes Fellenius by hand with the anchor's normal part on the base
   of slice 9, under the head, and with the side water thrusts: 1.534. OGR
   with both options (the side form, ``test_ordinary_side_water_v1584``)
   gives 1.5400, +0.39 %, inside the 0.5 % that the same slicing leaves on
   the unanchored stage; with neither it gave 1.6281, +6.1 %.
3. **Only an end-anchored support.** On any other type the option is the
   core's refusal (``support_force_at_head_refusal``), asked by the analysis
   and the API, and the engine ignores it.
4. **The bar holds no boundary** between the crossing and the head when the
   force enters at the head (``_held_boundaries``).
5. **Rule 7.** The option moves Fellenius; the module switch off is the
   crossing again.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_ordinary_side_water_v1584 import (  # noqa: E402
    SIDES, VM03_CIRCLE, _circle, _vm03)

VM03_ANCHORED = 1.534          # by hand, side thrusts, force at the head
HEAD, TAIL = (16.0, 9.0), (36.0, 9.0)


def _anchored(at_head: bool, type_id: str = "end_anchored"):
    from ogr_core.geometry import Vertex
    from ogr_core.support import (EndAnchored, ForceApplication,
                                  ForceOrientation, GroutedTieback,
                                  SupportInstance)
    p = _vm03()
    st = (EndAnchored(anchor_capacity=200.0, out_of_plane_spacing=2.0)
          if type_id == "end_anchored" else GroutedTieback())
    p.support_types = [st]
    p.supports = [SupportInstance(
        type_id=st.TYPE_ID, type_ref=st.id, head=Vertex(*HEAD),
        tail=Vertex(*TAIL), force_application=ForceApplication.PASSIVE,
        orientation=ForceOrientation.HORIZONTAL, name="A1",
        force_at_head=at_head)]
    return p


def _effects(p):
    from ogr_slip2d.slicer import slice_surface
    from ogr_slip2d.support_integration import compute_support_effects
    from ogr_slip2d.surface import SlipCircle
    c = SlipCircle(centre_x=VM03_CIRCLE[0], centre_y=VM03_CIRCLE[1],
                   radius=VM03_CIRCLE[2])
    sl = slice_surface(p, c, num_slices=20)
    return compute_support_effects(p, c, sl), sl


class _Switch:
    def __init__(self, on):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import support_integration as si
        self.old = si.FORCE_AT_HEAD_APPLIED
        si.FORCE_AT_HEAD_APPLIED = self.on

    def __exit__(self, *exc):
        from ogr_slip2d import support_integration as si
        si.FORCE_AT_HEAD_APPLIED = self.old
        return False


class TestWhereTheForceGoes:

    def test_the_slice_under_the_head_receives_it(self):
        cut, sl = _effects(_anchored(False))
        head, _ = _effects(_anchored(True))
        (c,), (h,) = cut, head
        s = sl.slices
        assert s[h.slice_index].base_x_left <= HEAD[0] <= \
            s[h.slice_index].base_x_right
        assert s[c.slice_index].base_x_left <= c.intersection_x <= \
            s[c.slice_index].base_x_right
        assert h.slice_index < c.slice_index
        assert h.at_head and not c.at_head
        for name in ("force_magnitude", "force_angle_rad", "force_h",
                     "force_v", "intersection_x", "intersection_y"):
            assert getattr(h, name) == getattr(c, name), name

    def test_another_type_keeps_the_crossing(self):
        (c,), _ = _effects(_anchored(False, "grouted_tieback"))
        (h,), _ = _effects(_anchored(True, "grouted_tieback"))
        assert h.slice_index == c.slice_index and not h.at_head


class TestTheVerificationManual:

    def test_fellenius_anchored_with_both_conventions(self):
        r = _circle(_anchored(True), SIDES, VM03_CIRCLE, n=20)
        assert r.is_valid
        assert abs(r.fos - VM03_ANCHORED) <= 0.005 * VM03_ANCHORED, r.fos


class TestTheRules:

    def test_the_analysis_refuses_it_on_another_type(self):
        from ogr_slip2d.analysis_runner import check_analysis_settings
        assert not check_analysis_settings(_anchored(True))
        said = " ".join(check_analysis_settings(
            _anchored(True, "grouted_tieback")))
        assert "'A1'" in said and "end-anchored" in said, said

    def test_the_api_refuses_it_on_another_type(self):
        from ogr_api.errors import Conflict
        from ogr_api.ops.supports import support_set
        from ogr_api import Workspace
        ws = Workspace()
        pid = ws.add(_anchored(False, "grouted_tieback")).id
        try:
            support_set(ws, project_id=pid, support="A1", force_at_head=True)
        except Conflict as exc:
            assert "end-anchored" in str(exc)
        else:
            raise AssertionError("the API took it")
        assert ws.get(pid).project.supports[0].force_at_head is False

    def test_the_api_sets_it_on_an_end_anchored_support(self):
        from ogr_api.ops.supports import support_set
        from ogr_api import Workspace
        ws = Workspace()
        pid = ws.add(_anchored(False)).id
        out = support_set(ws, project_id=pid, support="A1",
                          force_at_head=True)
        assert out["support"]["force_at_head"] is True
        assert ws.get(pid).project.supports[0].force_at_head is True


def test_no_boundary_is_held_by_a_force_at_the_head():
    from ogr_slip2d.support_integration import _held_boundaries
    cut, sl = _effects(_anchored(False))
    head, _ = _effects(_anchored(True))
    p = _anchored(True)
    assert _held_boundaries(p, sl.slices, cut, 1.0)
    assert _held_boundaries(p, sl.slices, head, 1.0) == ()


class TestTheOptionMovesTheNumber:

    def test_on_fellenius(self):
        off = _circle(_anchored(False), SIDES, VM03_CIRCLE, n=20).fos
        on = _circle(_anchored(True), SIDES, VM03_CIRCLE, n=20).fos
        assert on < off * 0.99, (off, on)

    def test_the_switch_off_is_the_crossing(self):
        off = _circle(_anchored(False), SIDES, VM03_CIRCLE, n=20).fos
        with _Switch(False):
            on = _circle(_anchored(True), SIDES, VM03_CIRCLE, n=20).fos
        assert on == off
