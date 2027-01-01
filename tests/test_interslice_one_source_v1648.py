# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The forces between slices have one source (v0.1.648, D569).

INVARIANT. On every face, the line of thrust, the free body diagram, the
arrows of the slice picked on the canvas and the slice panel show the SAME
force, the one the method resolved; and where what the method left does not
balance over the whole mass, all of them say so and none draws another.

* External: the interslice forces that EM 1110-2-1902 (USACE 2003), Appendix
  G, prints for its worked example (Figures G-7a and G-9), read from the state
  that is DRAWN. ``test_slice_data_v1624`` reads them from the panel.
* Identity: on each slice the forces drawn sum to zero, in x and in y, and
  each is the panel's. The far end carries none, so what the iteration of the
  method left opens the polygon of the last slice, and the state says how much
  (``closure``).

Until this version the drawing solved the slices again and scaled the ratios
of the method until the far end closed. That closure has several roots, and on
a plane both senses of the ratios close alike: on problem 59 of the bank's
manual 02 the first face got -15841 kN/m where the method has 1075.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

METHODS = ("spencer", "gle_morgenstern_price", "janbu_generalized",
           "corps_engineers_1", "corps_engineers_2", "lowe_karafiath")
_CACHE: dict = {}


def _plane():
    """A plane through the slope of the fixture, and one with a single
    bend: the surfaces on which the two senses of the ratios close alike."""
    from ogr_core.geometry import Polyline, Vertex
    from ogr_slip2d.surface import SlipSurface
    return [SlipSurface(polyline=Polyline(vertices=[Vertex(*p) for p in pts]))
            for pts in (((31.0, 0.6), (56.0, 12.0)),
                        ((30.0, 0.0), (44.0, 2.5), (57.0, 12.0)))]


def _results():
    """``(label, result)`` of every method on a circle, a polyline, a plane
    and a wedge, bare, with a support and with water and an earthquake."""
    if not _CACHE:
        from test_moment_summary_v1624 import (_circle, _kinds, _polyline,
                                               _project, _solve)
        for name, kw in (("bare", {}),
                         ("support", {"application": _kinds()[0]}),
                         ("ru, kh", {"water": True, "kh": 0.1})):
            p = _project(**kw)
            for k, surf in enumerate([_circle(), _polyline(p)] + _plane()):
                for mid in METHODS:
                    res = _solve(mid, p, surf, n=25)
                    if res.fos is not None:
                        _CACHE[name, k, mid] = res
    return list(_CACHE.items())


class TestAgainstTheManual:
    def _check(self, rows, water, fos, pub):
        from ogr_slip2d.postprocess import compute_interslice_state
        from test_modified_swedish_v198 import EM_THETA_PRINTED
        from test_slice_data_v1624 import TestAgainstTheManual as Column
        st = compute_interslice_state(Column()._result(rows, water, fos))
        assert st.ok
        theta, scale = math.radians(EM_THETA_PRINTED), max(pub)
        rounded = 0.0
        for i, z in enumerate(pub[:-1]):
            e, x = st.E[i + 1], st.X[i + 1]
            # whole kips and a whole degree, carried from slice to slice
            rounded += 1.5 + rows[i][0] * math.radians(0.5)
            assert abs(math.hypot(e, x) - z) <= 0.03 * scale, (i, e, x, z)
            for part, want in ((e, math.cos(theta)), (x, math.sin(theta))):
                assert abs(abs(part) - z * want) <= rounded, (i, e, x, z)

    def test_second_stage(self):
        from test_modified_swedish_v198 import EM_G9, EM_G9_F
        self._check(EM_G9, False, EM_G9_F, [r[-1] for r in EM_G9])

    def test_first_stage_with_water(self):
        from test_modified_swedish_v198 import EM_G7A, EM_G7A_F
        self._check(EM_G7A, True, EM_G7A_F, [r[6] for r in EM_G7A])


class TestTheDrawingIsThePanels:
    def test_each_face_has_one_force(self):
        from ogr_slip2d.postprocess import compute_interslice_state
        from ogr_slip2d.slice_data import slice_data
        seen = 0
        for key, res in _results():
            st, panel = compute_interslice_state(res), slice_data(res)
            if not st.ok:
                assert {d["e_left"].reason for d in panel} == {st.reason}, key
                continue
            seen += 1
            for i, d in enumerate(panel):
                assert (d["e_left"].value, d["e_right"].value,
                        d["x_left"].value, d["x_right"].value) == (
                    st.E[i], st.E[i + 1], st.X[i], st.X[i + 1]), (key, i)
        assert seen > 50, seen

    def test_the_forces_on_each_slice_sum_to_zero(self):
        from ogr_slip2d.postprocess import (compute_interslice_state,
                                            slice_forces_drawn)
        for key, res in _results():
            st = compute_interslice_state(res)
            if not st.ok:
                continue
            n = len(list(res.slices))
            for i in range(n):
                fs = [f for f in slice_forces_drawn(res, i, st) if f.balance]
                x, y = sum(f.fx for f in fs), sum(f.fy for f in fs)
                if i == n - 1:
                    assert abs(abs(x) - st.closure) < 1e-9 * st.e_max, key
                else:
                    assert math.hypot(x, y) < 1e-9 * st.e_max, (key, i, x, y)

    def test_the_methods_normals_and_shears(self):
        from ogr_slip2d.checks import equilibrium_fos
        from ogr_slip2d.postprocess import compute_interslice_state
        for key, res in _results():
            st = compute_interslice_state(res)
            if st.ok:
                assert st.N == list(res.base_normal_force), key
                f = equilibrium_fos(res)
                assert all(abs(abs(s) * f - t) < 1e-9 * (1.0 + t)
                           for s, t in zip(st.S, res.base_shear_strength)), key


def _unbalanced():
    """Spencer on a wedge where it finds no lambda: what it publishes leaves
    8.6 % of the largest thrust at the far end."""
    from test_postprocess_v122 import TestTensileAdmissibilityFilter as Wedge
    return Wedge()._eval(Wedge._DEGENERATE)


class TestWhereTheyDoNotBalance:
    def test_the_engine_gives_the_panels_reason(self):
        from ogr_slip2d.postprocess import (NOT_RECOVERED,
                                            compute_interslice_state)
        from ogr_slip2d.slice_data import slice_data
        res = _unbalanced()
        st = compute_interslice_state(res)
        assert (st.ok, st.reason, st.E) == (False, NOT_RECOVERED, [])
        assert all(d["e_left"].reason == NOT_RECOVERED
                   for d in slice_data(res))

    def test_the_window_draws_nothing_and_says_why(self):
        try:
            from PySide6.QtWidgets import QInputDialog
        except ImportError:
            return
        from ogr_slip2d.postprocess import NOT_RECOVERED
        from test_interpret_charts_v1435 import _iw, _language, _swapped
        iw, res = _iw(), _unbalanced()
        good = next(r for (_n, k, m), r in _results()
                    if k == 0 and m == "spencer")
        asked = []

        def number(*a, **k):
            asked.append(a)
            return 1, False

        before = iw._selected_result
        with _swapped(QInputDialog, "getInt", staticmethod(number)), \
                _swapped(iw, "_query_target", lambda: iw._selected_result):
            try:
                for lang, said in (("en", NOT_RECOVERED), (
                        "es", "no se pudieron recuperar las fuerzas entre "
                              "dovelas")):
                    with _language(lang):
                        iw._selected_result = res
                        iw.statusBar().clearMessage()
                        iw._toggle_thrust_line(True)
                        assert iw._thrust_items == []
                        assert said in iw.statusBar().currentMessage()
                        iw.statusBar().clearMessage()
                        assert iw._free_body_diagram() is None
                        # said before a slice is asked for
                        assert not asked
                        assert said in iw.statusBar().currentMessage()
                        iw._selected_result = good
                        iw._toggle_thrust_line(True)
                        assert iw._thrust_items
                        iw._free_body_diagram()
                        assert asked
                        asked.clear()
            finally:
                iw._selected_result = before
                iw._toggle_thrust_line(False)
                iw.statusBar().clearMessage()

    def test_a_method_that_resolves_them_is_not_moment_only(self):
        """Near the 5 % the note is that of the method's iteration."""
        import copy
        from ogr_slip2d.postprocess import compute_interslice_state
        res = copy.copy(next(r for (_n, k, m), r in _results()
                             if k == 0 and m == "spencer"))
        res.base_shear_strength = [1.005 * v for v in res.base_shear_strength]
        st = compute_interslice_state(res)
        assert st.ok and st.relative_closure > 0.001, st.relative_closure
        try:
            from test_interpret_charts_v1435 import _iw, _swapped
            iw = _iw()
        except ImportError:
            return
        with _swapped(iw, "_query_target", lambda: res):
            try:
                iw._toggle_thrust_line(True)
                said = iw.statusBar().currentMessage()
                assert "iteration of the method" in said, said
                assert "moment-only" not in said, said
            finally:
                iw._toggle_thrust_line(False)
                iw.statusBar().clearMessage()
