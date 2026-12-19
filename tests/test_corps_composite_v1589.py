# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.589 -- the Corps of Engineers' 1970 rapid-drawdown procedure as its
source states it (defect D544, cause H1).

THE SOURCE (rule 1). USACE EM 1110-2-1902 (2003), Appendix G, G-2b(2): the
second-stage strengths come from "the composite envelope", the lower bound
of the R and S envelopes, read at "the effective normal stress calculated
for the first stage"; G-2: "two complete sets of stability calculations",
no third. The worked example, G-5(2)(c)-(d) and Figure G-8: the envelopes
cross at sigma_i = (c_R - c')/(tan phi' - tan phi_R) = 4.13 ksf, and below
that stress the effective parameters give the strength. From v0.1.69 to
v0.1.588 the program read the R envelope alone and capped it with the
drained strength AFTER the drawdown (the third stage of Duncan, Wright &
Wong 1990, G-3d), so that Bishop would reproduce the 1.35 the appendix
publishes for the Modified Swedish method.

WHAT IS PINNED.

1. The envelope crossing of Figure G-8, 4.13 ksf, from the appendix's
   parameters (c' = 0, phi' = 30, c_R = 1.2 ksf, phi_R = 16).
2. The identity: every undrained slice of stage 2 gets
   min(c_R + sigma'_fc tan phi_R, c' + sigma'_fc tan phi') at its own
   stage-1 consolidation stress, and no cap pass follows (the answer is
   stage 2's).
3. Rule 7 of ``rapid_drawdown.CORPS_1970_COMPOSITE``: off, the v0.1.588
   procedure (Bishop 1.3315 on the appendix's circle; 1.3495 until the
   drained cap read the effective stress, v0.1.588); on, 1.22.

The published 1.35 itself, with the published method, is pinned in
``test_drawdown_usace_v169`` and ``test_drawdown_methods_v1108``.

Four single-circle drawdowns, about two seconds.
"""
from __future__ import annotations

import importlib
import math


def _appendix_g():
    return importlib.import_module("test_drawdown_methods_v1108") \
        ._appendix_g("corps_2")


def _circle():
    return importlib.import_module("test_drawdown_methods_v1108")._circle()


class _Switch:
    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import rapid_drawdown as rd
        self.old = rd.CORPS_1970_COMPOSITE
        rd.CORPS_1970_COMPOSITE = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d import rapid_drawdown as rd
        rd.CORPS_1970_COMPOSITE = self.old


def _bishop(project):
    from ogr_slip2d.methods.bishop import BishopSimplified
    from ogr_slip2d.rapid_drawdown import rapid_drawdown_fos
    return rapid_drawdown_fos(project, _circle(), BishopSimplified(),
                              num_slices=50, procedure="corps_2")


class TestTheCompositeEnvelope:

    def test_the_envelopes_cross_where_figure_g8_says(self):
        c_r, phi_r, c_s, phi_s = 1200.0, 16.0, 0.0, 30.0
        sigma_i = (c_r - c_s) / (math.tan(math.radians(phi_s))
                                 - math.tan(math.radians(phi_r)))
        assert round(sigma_i / 1000.0, 2) == 4.13, sigma_i

    def test_each_slice_gets_min_r_s_at_its_consolidation_stress(self):
        from ogr_slip2d import rapid_drawdown as rd

        seen = {}
        old_state, old_und = rd._stage1_state, rd._undrained_slices

        def state(*a, **k):
            seen["state"] = old_state(*a, **k)
            return seen["state"]

        def und(sl, tau):
            seen.setdefault("calls", []).append((sl, dict(tau)))
            return old_und(sl, tau)

        rd._stage1_state, rd._undrained_slices = state, und
        try:
            with _Switch(True):
                res = _bishop(_appendix_g())
        finally:
            rd._stage1_state, rd._undrained_slices = old_state, old_und

        assert len(seen["calls"]) == 1, "a cap pass followed stage 2"
        assert res.n_cap_passes == 0 and res.fos == res.fos_stage2
        sl2, tau = seen["calls"][0]
        assert len(tau) == 50
        t_r, t_s = math.tan(math.radians(16.0)), math.tan(math.radians(30.0))
        which = set()
        for i, s in tau.items():
            sigma, _ = rd._sample_state(seen["state"], sl2.slices[i].x_centre)
            r, eff = 1200.0 + sigma * t_r, sigma * t_s
            assert math.isclose(s, min(r, eff), rel_tol=1e-12), (i, s)
            which.add(r < eff)
        assert which == {True, False}, "both halves of the envelope are used"


class TestTheSwitch:

    def test_off_is_the_old_procedure_and_on_is_below_it(self):
        with _Switch(False):
            old = _bishop(_appendix_g()).fos
        with _Switch(True):
            new = _bishop(_appendix_g()).fos
        assert math.isclose(old, 1.3315, rel_tol=0.005), old
        assert math.isclose(new, 1.22, rel_tol=0.01), new
