# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.588 -- the drained cap of a rapid drawdown reads the EFFECTIVE normal
stress after the drawdown, sigma'_d = N/l - u (defect D544, cause H3).

THE SOURCE (rule 1). USACE EM 1110-2-1902 (2003), Appendix G, G-3d, the
strengths of the third stage of the improved procedure (Duncan, Wright &
Wong 1990): "The total normal stress on the base of each slice is calculated
by dividing the normal force, N, calculated in the second-stage computations
by the length of the base" (Eq. G-13), and "an approximate value of the
drained effective stress, sigma'_d, after steady-state seepage is
reestablished is computed by subtracting the pore water pressure from the
total stress" (Eq. G-14), with the pore pressure after the drawdown. Until
v0.1.587 the cap read N/l, the total stress: the undrained slices of stage
2 carry u = 0, so their N is total. The drained strength came out high
wherever the drawn-down level stands above the base, and the cap bit too
little: bank problem 096 (this appendix, Bishop) +1.55 % against the
reference's result, -0.01 % with the pore pressure subtracted.

WHAT IS PINNED.

1. The identity: every drained strength the cap reads is taken at
   N/l - u, with N the normal of the pass the cap reads and u the pore
   pressure of the drawn-down slicing, base by base.
2. The published examples 2 and 3 of the appendix, on its given circle:
   the improved procedure gives 1.44 with Simplified Bishop and with
   Spencer (G-8), within 1 %.
3. Rule 7 of the switch ``rapid_drawdown.DRAINED_CAP_EFFECTIVE``: off, the
   cap reads the total stress and the factor rises; with the drawn-down
   level below every base (u = 0) the switch changes nothing.

Six single-circle drawdowns, about two seconds.
"""
from __future__ import annotations

import importlib
import math

PUBLISHED_DWW = 1.44            # EM 1110-2-1902, G-8, examples 2 and 3


def _appendix_g(**kw):
    return importlib.import_module("test_drawdown_methods_v1108") \
        ._appendix_g("duncan_wright", **kw)


def _circle():
    return importlib.import_module("test_drawdown_methods_v1108")._circle()


def _run(project, method_id="bishop_simplified", n=50):
    from ogr_slip2d.methods import method_registry
    from ogr_slip2d.rapid_drawdown import rapid_drawdown_fos
    return rapid_drawdown_fos(project, _circle(), method_registry()[method_id](),
                              num_slices=n, procedure="duncan_wright")


class _Switch:
    def __init__(self, on: bool):
        self.on = on

    def __enter__(self):
        from ogr_slip2d import rapid_drawdown as rd
        self.old = rd.DRAINED_CAP_EFFECTIVE
        rd.DRAINED_CAP_EFFECTIVE = self.on
        return self

    def __exit__(self, *exc):
        from ogr_slip2d import rapid_drawdown as rd
        rd.DRAINED_CAP_EFFECTIVE = self.old


class TestTheCapReadsTheEffectiveStress:

    def test_every_drained_strength_is_read_at_n_over_l_minus_u(self):
        from ogr_slip2d import rapid_drawdown as rd
        from ogr_slip2d.methods import method_registry

        results, sigmas, drawn = [], [], {}
        inner = method_registry()["bishop_simplified"]()

        class Spy:
            def compute_fos(self, *a, **k):
                r = inner.compute_fos(*a, **k)
                results.append(r)
                return r

            def __getattr__(self, name):
                return getattr(inner, name)

        old_comp, old_und = rd.composite_strength, rd._undrained_slices

        def comp(tau, sigma, c, phi):
            sigmas.append(sigma)
            return old_comp(tau, sigma, c, phi)

        def und(sl, tau):
            drawn.setdefault("sl2", sl)
            drawn.setdefault("keys", sorted(tau))
            return old_und(sl, tau)

        rd.composite_strength, rd._undrained_slices = comp, und
        try:
            with _Switch(True):
                rd.rapid_drawdown_fos(_appendix_g(), _circle(), Spy(),
                                      num_slices=50,
                                      procedure="duncan_wright")
        finally:
            rd.composite_strength, rd._undrained_slices = old_comp, old_und

        keys, sl2 = drawn["keys"], drawn["sl2"]
        assert sigmas and len(sigmas) % len(keys) == 0
        assert any(sl2.slices[i].pore_pressure > 0.0 for i in keys)
        for k, sigma in enumerate(sigmas):
            p, j = divmod(k, len(keys))
            # pass p reads the normals of the result after stage 1 and p caps
            read = results[1 + p]
            i = keys[j]
            s = sl2.slices[i]
            want = max(0.0, read.base_normal_force[i]) / s.base_length \
                - s.pore_pressure
            assert math.isclose(sigma, want, rel_tol=1e-12, abs_tol=1e-9), (
                k, sigma, want)


class TestThePublishedExamples:

    def test_the_improved_procedure_gives_1_44(self):
        with _Switch(True):
            for mid in ("bishop_simplified", "spencer"):
                fos = _run(_appendix_g(), mid).fos
                assert math.isclose(fos, PUBLISHED_DWW, rel_tol=0.01), (
                    mid, fos)


class TestTheSwitch:

    def test_off_the_cap_reads_the_total_stress_and_the_factor_rises(self):
        with _Switch(True):
            on = _run(_appendix_g()).fos
        with _Switch(False):
            off = _run(_appendix_g()).fos
        assert off > on * 1.005, (on, off)

    def test_no_pore_pressure_after_the_drawdown_changes_nothing(self):
        # the drawn-down level below the foundation: u = 0 on every base
        with _Switch(True):
            on = _run(_appendix_g(final_y=-1.0)).fos
        with _Switch(False):
            off = _run(_appendix_g(final_y=-1.0)).fos
        assert on == off, (on, off)
