# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
D536 (v0.1.562): a slice base in tension resists with ``max(0, c + sigma'
tan phi)``, never with a negative strength. Here for Spencer and GLE, the
methods whose base normal carries the inter-slice shear (v0.1.560 and
v0.1.561 did the other eight).

The invariants
--------------
1. ``interslice.solve_branch`` solves a slice whose strength at the state of
   the pass would be negative with no soil shear on its base: its normal is
   the vertical equilibrium of the slice with its two inter-slice shears
   and no base shear. The slices of the published state are in
   ``details["tension_zero_strength"]``, with a strength of 0.
2. Interpret rebuilds that state from the published ratios: on those
   slices no shear and the method's own normal, and the march closes.
3. Nothing moves on a surface with no base in tension at its solution
   beyond the tolerance it was solved to. Not bit for bit, as in the other
   eight methods: the branch iterates F and X together, and an early pass
   can put a crest base in tension that the solution does not (measured on
   the dry slope below: 8e-9 relative at a tolerance of 1e-6).

The references (rule 1)
-----------------------
Identities, on the artesian crest of ``test_tension_zero_strength_v1561``
(three crest slices floored at the published state): the inter-slice march
of the interpretation, which solves each slice's two force equations from
the published ratios independently of the branch solver, reproduces the
normals the method published and closes; with the list emptied it does not
reproduce them. The reference program's results store both parts of the
strength as zero on every base where c + sigma' tan phi < 0 (v0.1.560's
changelog has the census).

Cost: four 30-slice circles at a tight tolerance, about a second.
"""
from __future__ import annotations

import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from test_tension_zero_strength_v1561 import _run  # noqa: E402

_CACHE: dict = {}


def _res(method_id, on=True, ru=1.3):
    key = (method_id, on, ru)
    if key not in _CACHE:
        _CACHE[key] = _run(method_id, ru=ru, on=on, tolerance=1e-6)
    return _CACHE[key]


_METHODS = ("spencer", "gle_morgenstern_price")


class TestTheBranchFloorsTheCrest:
    def test_three_crest_slices_publish_no_strength(self):
        for mid in _METHODS:
            r = _res(mid)
            assert r.converged, mid
            assert r.details["tension_floor"] is True
            idx = r.details["tension_zero_strength"]
            assert 0 < len(idx) < 10, (mid, idx)
            slist = list(r.slices)
            for i in idx:
                assert r.base_shear_strength[i] == 0.0
                # The crest is at x = 30; the floored ones are next to it.
                assert slist[i].base_x_left > 24.0, (mid, i)

    def test_the_switch_moves_it(self):
        """Rule 7: the factor rises, as Bishop's does, by more than 1 %."""
        for mid in _METHODS:
            on, off = _res(mid), _res(mid, on=False)
            assert off.details["tension_zero_strength"] == []
            assert on.fos > off.fos * 1.01, (mid, on.fos, off.fos)


class TestTheInterpretationMarchesWhatWasSolved:
    def test_it_rebuilds_the_method_s_normals(self):
        from ogr_slip2d.postprocess import compute_interslice_state
        for mid in _METHODS:
            r = _res(mid)
            st = compute_interslice_state(r)
            assert st.ok, mid
            assert st.relative_closure < 1e-4, (mid, st.relative_closure)
            for i in r.details["tension_zero_strength"]:
                assert st.S[i] == 0.0
                assert math.isclose(st.N[i], r.base_normal_force[i],
                                    rel_tol=1e-4), (mid, i, st.N[i])

    def test_with_the_list_emptied_it_does_not(self):
        """v0.1.648 (D569) -- marched here: the state drawn is read from the
        result and not solved again."""
        from ogr_slip2d import postprocess as pp
        for mid in _METHODS:
            r = _res(mid)
            d, idx = r.details, r.details["tension_zero_strength"]
            st = min((pp._march(list(r.slices),
                                [g * q for q in d["boundary_ratios"]],
                                pp.equilibrium_fos(r), d["kh"], d["kv"],
                                envelope_stress=d.get("envelope_stress"),
                                slide_sign=d["slide_sign"])
                      for g in (1.0, -1.0)), key=lambda s: s.closure)
            assert any(
                abs(st.N[i] - r.base_normal_force[i])
                > 1e-2 * abs(r.base_normal_force[i]) for i in idx), mid


class TestNothingInTension:
    def test_a_dry_slope_moves_inside_its_tolerance(self):
        for mid in _METHODS:
            on = _res(mid, ru=0.0)
            off = _res(mid, on=False, ru=0.0)
            assert on.details["tension_zero_strength"] == [], mid
            assert abs(on.fos - off.fos) < 1e-6, (mid, on.fos, off.fos)
