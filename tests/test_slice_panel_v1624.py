# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The Slice Data panel of Interpret (spec 012, RF-1 to RF-3).

INVARIANT.

* What the panel prints is what ``ogr_slip2d.slice_data`` says, and a datum
  that does not apply says «not applicable» and why, in the language of the
  interface; no row is a zero that stands for that.
* ◀ and ▶ move the table AND the mark on the canvas to the slice beside, and
  are off at the ends; a surface picked on the canvas or in the list shows its
  first slice with the method's numbers, which read «—» before.
* A row unticked is gone from the table and from the copy; one row can be
  copied by itself.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtWidgets import QApplication  # noqa: E402

_STATE: dict = {}


def _run(mid):
    from ogr_slip2d.methods.base import method_registry
    from ogr_slip2d.search import GridSearch
    from test_moment_summary_v1624 import _project
    if mid not in _STATE:
        p = _STATE.setdefault("project", _project(water=True, kh=0.05))
        _STATE[mid] = GridSearch(
            method=method_registry()[mid](), grid_x=(30, 42),
            grid_y=(20, 32), grid_nx=2, grid_ny=2, radius_increment=4,
            min_radius=5, num_slices=12, min_area=0.5).run(p)
    return _STATE["project"], _STATE[mid]


class _Window:
    def __init__(self, mid="spencer", lang="en"):
        self.mid, self.lang = mid, lang

    def __enter__(self):
        from ogr_gui.i18n import current_language, set_language
        from ogr_gui.interpret_window import InterpretWindow
        QApplication.instance() or QApplication([])
        self._before = current_language()
        set_language(self.lang)
        p, r = _run(self.mid)
        self.w = InterpretWindow(p, {self.mid: r}, None)
        return self.w

    def __exit__(self, *_exc):
        from ogr_gui.i18n import set_language
        set_language(self._before)
        self.w.close()
        self.w.deleteLater()
        QApplication.processEvents()


def _row(w, label) -> str:
    from ogr_gui.i18n import tr
    t = w.slice_dock.table
    for i in range(t.rowCount()):
        if t.item(i, 0).text() == tr(label):
            return t.item(i, 1).text()
    raise AssertionError(label)


def _marks(w) -> list:
    """The outline of the slice marked on the canvas."""
    from PySide6.QtWidgets import QGraphicsPolygonItem
    return [i for i in w.canvas.scene().items()
            if getattr(i, "_is_slice_highlight", False)
            and isinstance(i, QGraphicsPolygonItem)]


class TestTheRows:
    ROWS = {"E left (kN/m)": "e_left", "X right (kN/m)": "x_right",
            "Resultant left (kN/m)": "z_left",
            "Resultant angle right (°)": "z_angle_right",
            "Horizontal seismic force, +x (kN/m)": "seismic_h",
            "Frictional part of τ_f (kPa)": "strength_friction",
            "Cohesive part of τ_f (kPa)": "strength_cohesion",
            "Positive pore pressure (kPa)": "positive_pore_pressure"}

    def test_the_values_are_the_engines(self):
        from ogr_slip2d.slice_data import slice_data
        with _Window() as w:
            res = w.search_result.critical
            i = len(res.slices) // 2
            w._show_slice(res.slices[i], res)
            data = slice_data(res)[i]
            for label, key in self.ROWS.items():
                assert data[key].value is not None, (label, data[key])
                assert abs(float(_row(w, label)) - data[key].value) \
                    <= 0.00501, label
            assert float(_row(w, "Top y left (m)")) == round(
                res.slices[i].top_y_left, 3)
            assert "friction angle: 20 °" in _row(w, "Strength parameters")

    def test_what_does_not_apply_says_why(self):
        for lang, said, why in (
                ("en", "not applicable (", "does not resolve"),
                ("es", "no aplica (", "no resuelve")):
            with _Window("bishop_simplified", lang) as w:
                res = w.search_result.critical
                w._show_slice(res.slices[3], res)
                for label in ("E left (kN/m)", "Resultant right (kN/m)"):
                    assert _row(w, label).startswith(said), _row(w, label)
                    assert why in _row(w, label)
                for label in ("Vertical seismic force, downwards (kN/m)",
                              "Matric suction (kPa)", "E′ left (kN/m)",
                              "Excess pore pressure (kPa)"):
                    assert _row(w, label).startswith(said), _row(w, label)

    def test_every_reason_has_its_spanish(self):
        from ogr_gui.i18n import _DICTS
        from ogr_slip2d import slice_data as D
        reasons = [v for k, v in vars(D).items()
                   if k.isupper() and isinstance(v, str)]
        assert len(reasons) > 10
        assert [r for r in reasons if r not in _DICTS["es"]] == []


class TestFromSliceToSlice:
    def test_the_table_and_the_mark_move_together(self):
        with _Window() as w:
            res = w.search_result.critical
            w._show_slice(res.slices[0], res)
            dock = w.slice_dock
            assert not dock.btn_previous.isEnabled()
            for i in range(1, len(res.slices)):
                dock.btn_next.click()
                assert dock.current() == (res.slices[i], res)
                assert _row(w, "Slice Number") == str(i + 1)
                (mark,) = _marks(w)
                s = res.slices[i]
                box = mark.polygon().boundingRect()
                assert abs(box.left() - s.base_x_left) < 1e-9
                assert abs(box.right() - s.base_x_right) < 1e-9
            assert not dock.btn_next.isEnabled()
            dock.btn_previous.click()
            assert _row(w, "Slice Number") == str(len(res.slices) - 1)
            assert dock.btn_next.isEnabled()

    def test_a_surface_of_the_list_brings_the_methods_numbers(self):
        with _Window() as w:
            w._on_surface_picked(1)
            assert _row(w, "Base normal force N (kN/m)") != "—"
            assert len(_marks(w)) == 1
            w.slice_dock.clear_slice()
            res = w.search_result.critical
            sd = res.surface.to_dict()
            w._on_canvas_click_default(sd["centre_x"], sd["centre_y"])
            assert _row(w, "Base normal force N (kN/m)") != "—"


class TestTheRowsShown:
    def test_a_box_takes_its_row_from_the_table_and_the_copy(self):
        with _Window() as w:
            res, dock = w.search_result.critical, w.slice_dock
            w._show_slice(res.slices[2], res)
            full = dock.as_tsv()
            dock.choose_rows()
            dlg = dock._rows_dialog
            assert not dlg.isModal()
            dlg.set_shown("Width b (m)", False)
            left = dock.as_tsv()
            assert "Width b (m)" in full and "Width b (m)" not in left
            assert len(left.split("\n")) == len(full.split("\n")) - 1
            dlg.btn_none.click()
            assert dock.as_tsv() == ""
            dlg.set_shown("Material", True)
            assert dock.as_tsv().split("\n") == ["─ Material ─",
                                                 "Material\tS"]
            dock.btn_next.click()                # and it stays so
            assert len(dock.as_tsv().split("\n")) == 2
            dlg.btn_all.click()
            assert len(dock.as_tsv().split("\n")) == len(full.split("\n"))
            dlg.close()

    def test_one_row_by_itself(self):
        with _Window() as w:
            res, dock = w.search_result.critical, w.slice_dock
            w._show_slice(res.slices[2], res)
            dock.table.selectRow(1)
            dock.act_copy_rows.trigger()
            assert QApplication.clipboard().text() == "Slice Number\t3"
