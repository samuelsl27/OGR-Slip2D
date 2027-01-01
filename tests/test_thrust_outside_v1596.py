# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""The line of thrust where it leaves the sliding mass (v0.1.596, D504).

Invariants:

* the published height of each face is the one the equilibrium of the whole
  mass on its side gives. Taken here from the moments about the origin of
  all that acts on that side, in one sum, and not slice by slice: a line
  outside the mass is what the forces of the method say, not the traversal;
* what the mass lacks of moment balance is small with Spencer and not with
  the force equilibrium procedures, which do not solve for where the
  interslice forces act (Duncan, Wright & Brandon 2014, Table 6.2, p. 106,
  and p. 236);
* Interpret draws that stretch in another stroke and says why; the pieces
  marked are those off the mass, and nothing else of the line moves.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).parent))

METHODS = ("spencer", "lowe_karafiath", "corps_engineers_2")
_CACHE: dict = {}


def _case(mid):
    """The demo slope, 25 slices on one circle through its toe."""
    if mid not in _CACHE:
        from ogr_core.project.demo import build_demo_project
        from ogr_slip2d.methods import method_registry
        from ogr_slip2d.postprocess import compute_interslice_state
        from ogr_slip2d.slicer import slice_surface
        from ogr_slip2d.surface import SlipCircle
        p = _CACHE.setdefault("project", build_demo_project())
        c = SlipCircle(centre_x=36.0, centre_y=31.0, radius=16.031)
        r = method_registry()[mid]().compute_fos(
            p, c, slice_surface(p, c, num_slices=25))
        assert r.fos is not None, r.error_message
        st = compute_interslice_state(r)
        assert st.ok
        _CACHE[mid] = (r, list(r.slices), st)
    return _CACHE[mid]


def _moments(r, st, slices):
    """Moment about the origin of what acts on ``slices`` but the faces.

    v0.1.648 (D569) -- with what the iteration of the method left
    unbalanced: its free end carries no force, so it stays on the last
    slice, whose moments are taken about its base midpoint."""
    from ogr_slip2d.postprocess import slice_forces_drawn
    total = 0.0
    for i in slices:
        fs = [f for f in slice_forces_drawn(r, i, st) if f.balance]
        total += sum(f.x * f.fy - f.y * f.fx for f in fs
                     if f.name not in ("Z_L", "Z_R"))
        if i == len(r.slices) - 1:
            s = list(r.slices)[i]
            total -= (0.5 * (s.base_x_left + s.base_x_right)
                      * sum(f.fy for f in fs)
                      - 0.5 * (s.base_y_left + s.base_y_right)
                      * sum(f.fx for f in fs))
    return total


# ======================================================================
class TestWhereTheForcesAct:

    def test_each_side_of_the_mass_is_in_equilibrium(self):
        for mid in METHODS:
            r, sl, st = _case(mid)
            n, m = len(sl), len(sl) // 2
            for j in range(1, n):
                if j in (m, m + 1) or abs(st.E[j]) < 1e-3:
                    continue            # where the two traversals meet
                x = sl[j].base_x_left
                if j < m:               # the right face pushes with (-E, -X)
                    known, s = _moments(r, st, range(j)), -1.0
                else:
                    known, s = _moments(r, st, range(j, n)), 1.0
                y = (known + s * x * st.X[j]) / (s * st.E[j])
                assert abs(y - st.y_thrust[j]) < 1e-6 * (1 + abs(y)), (
                    mid, j, y, st.y_thrust[j])

    def test_what_the_mass_lacks_is_the_methods(self):
        lack = {}
        for mid in METHODS:
            r, sl, st = _case(mid)
            height = max(s.top_y_left - s.base_y_left for s in sl)
            lack[mid] = abs(_moments(r, st, range(len(sl)))) / (
                st.e_max * height)
        assert lack["spencer"] < 0.1
        assert lack["corps_engineers_2"] > 5 * lack["spencer"], lack


class TestThePieces:

    def _inside(self, sl, x, y):
        s = next(s for s in sl if s.base_x_left <= x <= s.base_x_right)
        t = (x - s.base_x_left) / (s.base_x_right - s.base_x_left)
        lo = s.base_y_left + t * (s.base_y_right - s.base_y_left)
        hi = s.top_y_left + t * (s.top_y_right - s.top_y_left)
        return lo <= y <= hi

    def test_a_piece_is_marked_when_it_is_off_the_mass(self):
        from ogr_slip2d.postprocess import thrust_line_pieces, thrust_outside
        for mid in METHODS:
            _r, sl, st = _case(mid)
            pieces = thrust_line_pieces(sl, st)
            for out, ((x0, y0), (x1, y1)) in pieces:
                for t in (0.05, 0.5, 0.95):
                    assert self._inside(sl, x0 + t * (x1 - x0),
                                        y0 + t * (y1 - y0)) is not out
            ends = {round(p[0], 9): out for out, pts in pieces for p in pts}
            for j, out in enumerate(thrust_outside(sl, st)):
                x = sl[j].base_x_left if j < len(sl) else None
                if x is not None and round(x, 9) in ends:
                    assert ends[round(x, 9)] == out, (mid, j)

    def test_the_pieces_are_the_whole_line(self):
        from ogr_slip2d.postprocess import thrust_line_pieces
        for mid in METHODS:
            _r, sl, st = _case(mid)
            seen = {}
            for _out, pts in thrust_line_pieces(sl, st):
                for x, y in pts:
                    seen[round(x, 9)] = y
            for j in range(1, len(sl)):
                assert abs(seen[round(sl[j].base_x_left, 9)]
                           - st.y_thrust[j]) < 1e-9


def _window(mid):
    """An Interpret of its own on the one surface of ``_case``."""
    from PySide6.QtWidgets import QApplication
    from ogr_gui.interpret_window import InterpretWindow
    from ogr_slip2d.search import SearchResult
    QApplication.instance() or QApplication([])
    sr = SearchResult(method_id=mid)
    sr.evaluations = [_case(mid)[0]]
    return InterpretWindow(_CACHE["project"], {mid: sr}, None)


class TestInterpret:

    def _shown(self, mid):
        from PySide6.QtCore import Qt
        import test_interpret_charts_v1435 as C
        iw = _window(mid)
        try:
            with C._language("en"):
                iw._thrust_visible = True
                iw._redraw_thrust_line()
                styles = [it.pen().style() for it in iw._thrust_items]
                return ([s == Qt.PenStyle.DotLine for s in styles],
                        iw.statusBar().currentMessage())
        finally:
            iw.close()

    def test_the_two_strokes_and_the_reason(self):
        from ogr_slip2d.postprocess import thrust_outside
        dotted, said = self._shown("corps_engineers_2")
        n = sum(thrust_outside(*_case("corps_engineers_2")[1:]))
        assert n and dotted == [False, True]
        assert "(%d of 24 faces)" % n in said
        assert "does not give where" in said
        _dotted, said = self._shown("spencer")
        assert "does not give where" not in said, said

    def test_the_free_body_says_it(self):
        from PySide6.QtWidgets import QInputDialog
        import test_interpret_charts_v1435 as C
        from ogr_slip2d.postprocess import thrust_outside
        r, sl, st = _case("corps_engineers_2")
        out = thrust_outside(sl, st)
        both = next(i for i in range(len(sl)) if out[i] and out[i + 1])
        none = next(i for i in range(1, len(sl) - 1)
                    if not out[i] and not out[i + 1])
        iw = _window("corps_engineers_2")
        try:
            for i, want in ((both, True), (none, False)):
                with C._no_modals(), C._language("en"), C._swapped(
                        QInputDialog, "getInt",
                        staticmethod(lambda *a, **k: (i + 1, True))):
                    dlg = iw._free_body_diagram()
                text = " ".join(" ".join(C._texts_of_figure(dlg)).split())
                dlg.close()
                assert ("Outside the slice: Z_L, Z_R;" in text) is want
        finally:
            iw.close()
