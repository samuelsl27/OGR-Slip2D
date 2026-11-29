# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López — Universidad Politécnica de Cartagena
"""
v0.1.526 (D466) — when H of Sarma's solver overflows before the descent finds
a change of sign, ``solve`` says so with its own code, ``SARMA_OVERFLOW``,
instead of reading the nan as a sign.

THE DEFECT
    ``_polynomial`` multiplies one factor per wedge, each growing as tan φ/F,
    and with many wedges the products pass 1e308 at a small F: on the circle
    of D452 (vertical faces, φ 30°, c 1, Ru 0.7) H is not finite below
    F = 0.0149 with 200 wedges and 0.0782 with 400, in the array AND in the
    scalar arithmetic, at the same points (the bench's
    ``_auditoria/P9_D466/medir_d466.py``). ``_first_change`` read a nan as
    "not positive". From a negative H at F = ∞ (every q positive, the usual
    case) the descent went past the zone, and the surface came out
    SARMA_NO_ROOT, "Kc stays below kh down to 0.01", with the zone never
    looked at. From a positive one (an odd number of negative q: a face more
    than 90° from its base) the nan was a change of sign, and Brent, given a
    nan end, raised ValueError.

THE INVARIANT
    * on the real 200-wedge circle, the descent from just above the zone
      stops with ``_Overflow`` at a factor where H is still finite, and the
      next trial factor down is not finite;
    * on a single wedge with a known root (F = tan φ/tan α, Sarma 1973 with
      one wedge is the infinite slope), with H made not finite below a cut
      that lies above that root, ``solve`` gives SARMA_OVERFLOW with the
      cut, in both signs of H at F = ∞; the root itself stays untouched
      without the cut (rule 1: a closed form);
    * the mutant, ``math.isfinite`` of the solver always true, is the solver
      of v0.1.525: SARMA_NO_ROOT in one sign and ValueError in the other
      (rule 7: the guard moves the outcome);
    * the factor of the circle does not move: 0.821552 with 200 wedges, the
      largest root, above the zone.

    The nan of the synthetic cases is put in ``_polynomial`` by a wrapper,
    because no real surface measured reaches the zone (the comb of D452/D457
    keeps the circle's largest root near 0.82 for any kh): the wrapper is
    what lets the test reach both signs.

COST
    The 200-wedge circle is sliced once and its frame shared; about 3 s.
"""
import math
import os
import sys
import types

import numpy as np

sys.path.insert(0, os.path.dirname(__file__))

import test_sarma_wedges_v1463 as W63  # noqa: E402

_FRAME: dict = {}


def _circle(n):
    """D452's circle with ``n`` vertical faces and its solver frame, computed
    here and not taken from ``test_sarma_sweep_v1487``'s memo (the rule of
    ``test_shared_test_caches_v1378``)."""
    if n not in _FRAME:
        from ogr_core.materials import Material, MohrCoulomb, PorePressureType
        from ogr_core.project import Project
        from ogr_slip2d.analysis_runner import evaluate_surfaces
        from ogr_slip2d.sarma import solver as SV
        from ogr_slip2d.sarma.wedges import to_solver
        from ogr_slip2d.surface import SlipCircle
        p = Project("v1526 circle")
        W63._external(p, ((0, 0), (80, 0), (80, 20), (40, 20), (20, 10),
                          (0, 10)))
        soil = Material(name="soil", unit_weight=18.0,
                        strength=MohrCoulomb(cohesion=1.0,
                                             friction_angle=30.0))
        soil.pore_pressure = PorePressureType.RU_COEFFICIENT
        # The Ru of D452's circle was taken on γsat = 20, switched on with
        # no water table. Since OGR-Core 0.2.17 (D249) σv is the column,
        # saturated only under a water table, so the circle carries no
        # γsat and its Ru is written on γ = 18: u = 0.7·20·z = 14·z and
        # W = 18·z, as before.
        soil.ru = 0.7 * 20.0 / 18.0
        p.materials = [soil]
        p.settings.sarma.tolerance = 1e-12
        p.settings.sarma.slice_angles = "vertical"
        p.settings.sarma.num_slices = n
        r = evaluate_surfaces(p, SlipCircle(centre_x=30, centre_y=35,
                                            radius=26),
                              ["sarma"]).results["sarma"]
        si = to_solver(r.slices, 0.0, 0.0)
        _FRAME[n] = (si, SV._frame(si.bases, si.faces, si.slide_sign,
                                   si.head_thrust))
    return _FRAME[n]


def _one_wedge(alpha_deg, phi_deg):
    from ogr_slip2d.sarma.solver import Base, Face
    a, p = math.radians(alpha_deg), math.radians(phi_deg)
    return ([Base(a, 10.0, 500.0, 500.0, 0.0, 0.0, math.tan(p))],
            [Face(0.0, 0.0), Face(0.0, 0.0)])


class _Cut:
    """``_polynomial`` not finite below ``f_cut`` (g above 1/f_cut), and with
    ``flip`` its three parts negated: Kc is the same, and H and Q change
    sign, as an odd number of negative q would make them."""

    def __init__(self, f_cut, flip=False):
        self.g_cut, self.flip = 1.0 / f_cut, flip

    def __enter__(self):
        from ogr_slip2d.sarma import solver as SV
        self.SV, self.orig = SV, SV._polynomial
        orig, g_cut, s = self.orig, self.g_cut, (-1.0 if self.flip else 1.0)

        def cut(fr, g, ops=SV._SCALAR):
            zn, zd, Q = orig(fr, g, ops)
            if np.ndim(g):
                bad = np.asarray(g) > g_cut
                nan = np.where(bad, np.nan, 1.0)
                return s * zn * nan, s * zd * nan, s * Q * nan
            if g > g_cut:
                return math.nan, math.nan, math.nan
            return s * zn, s * zd, s * Q
        SV._polynomial = cut
        return self

    def __exit__(self, *exc):
        self.SV._polynomial = self.orig
        return False


class _Mutant:
    """The solver of v0.1.525: every H is finite to it."""

    def __enter__(self):
        from ogr_slip2d.sarma import solver as SV
        self.SV, self.orig = SV, SV.math
        SV.math = types.SimpleNamespace(
            **{k: getattr(math, k) for k in dir(math) if not k.startswith("_")})
        SV.math.isfinite = lambda x: True
        return self

    def __exit__(self, *exc):
        self.SV.math = self.orig
        return False


def _solve(bases, faces):
    from ogr_slip2d.sarma.solver import solve
    return solve(bases, faces, tolerance=1e-13)


# tan 2° / tan 30°: the infinite slope, one wedge, c = 0
_F_EXACT = math.tan(math.radians(2.0)) / math.tan(math.radians(30.0))
_F_CUT = 0.1


class TestTheRealCircle:
    def test_the_descent_stops_at_the_zone(self):
        from ogr_slip2d.sarma import solver as SV
        _si, fr = _circle(200)
        F_hi = 0.0150
        h_hi = SV._H(fr, 1.0 / F_hi, 0.0)
        assert math.isfinite(h_hi)
        got = SV._first_change(fr, 0.0, F_hi, h_hi, SV._SCALAR)
        assert isinstance(got, SV._Overflow), got
        assert 0.01486 < got.F <= F_hi, got.F
        assert math.isfinite(SV._H(fr, 1.0 / got.F, 0.0))
        with np.errstate(all="ignore"):
            assert not math.isfinite(SV._H(fr, 1.0 / 0.0148, 0.0))

    def test_its_factor_does_not_move(self):
        si, _fr = _circle(200)
        from ogr_slip2d.sarma.solver import solve
        sol = solve(si.bases, si.faces, slide_sign=si.slide_sign,
                    head_thrust=si.head_thrust, tolerance=1e-12)
        assert sol.fos is not None and abs(sol.fos - 0.821552) < 1e-6, sol.fos


class TestASingleWedge:
    def test_the_root_without_the_cut(self):
        sol = _solve(*_one_wedge(30.0, 2.0))
        assert sol.fos is not None
        assert abs(sol.fos - _F_EXACT) < 1e-9, (sol.fos, _F_EXACT)

    def test_the_cut_lies_above_the_root(self):
        assert _F_EXACT < _F_CUT

    def test_negative_h_at_infinity_says_overflow(self):
        from ogr_slip2d import messages as msg
        with _Cut(_F_CUT):
            sol = _solve(*_one_wedge(30.0, 2.0))
        assert sol.fos is None and sol.code == msg.SARMA_OVERFLOW, sol.code
        assert sol.args["wedges"] == 1
        assert sol.args["f_stop"] >= _F_CUT
        assert sol.message == msg.text(msg.SARMA_OVERFLOW, **sol.args)
        assert "overflows" in sol.message

    def test_positive_h_at_infinity_says_overflow(self):
        from ogr_slip2d import messages as msg
        from ogr_slip2d.sarma import solver as SV
        b, f = _one_wedge(30.0, 2.0)
        with _Cut(_F_CUT, flip=True):
            fr = SV._frame(b, f, 1, 0.0)
            assert SV._H(fr, 0.0, 0.0) > 0.0   # the sign this case is for
            sol = _solve(b, f)
        assert sol.fos is None and sol.code == msg.SARMA_OVERFLOW, sol.code
        assert sol.args["f_stop"] >= _F_CUT

    def test_the_mutant_is_the_old_solver(self):
        from ogr_slip2d import messages as msg
        b, f = _one_wedge(30.0, 2.0)
        with _Mutant(), _Cut(_F_CUT):
            sol = _solve(b, f)
        assert sol.fos is None and sol.code == msg.SARMA_NO_ROOT, sol.code
        raised = None
        with _Mutant(), _Cut(_F_CUT, flip=True):
            try:
                _solve(b, f)
            except ValueError as e:
                raised = e
        assert raised is not None and "NaN" in str(raised), raised

    def test_the_method_gives_the_census_reason_of_no_root(self):
        # the code is finer than the reason: the census of invalid surfaces
        # counts an overflow where it counted the NO_ROOT it replaces
        from ogr_slip2d import messages as msg
        from ogr_slip2d.methods import sarma as M
        assert M._REASONS[msg.SARMA_OVERFLOW] == M._REASONS[msg.SARMA_NO_ROOT]
