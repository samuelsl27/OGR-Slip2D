# SPDX-License-Identifier: AGPL-3.0-or-later
# Copyright (C) 2026 Samuel Sáez López
"""
The pieces of spec 012 used one after the other: what the review of the two
versions found when it mixed them.

INVARIANT.

* A number and the name of the method beside it are of the same surface.
* A click made for a query draws nothing in the project, and an Interpret
  left on an earlier model undoes nothing in the new one.
* Paper gets the colours of paper in either theme.
* What two controls say of one thing (the rows, the drawing and its preview,
  the view and its export) is the same.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from PySide6.QtCore import QEvent, QPoint, Qt  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402
from test_interpret_annotations_v1624 import (_Windows, _click,  # noqa: E402
                                              _entry)
from test_interpret_comparisons_v1625 import _axes  # noqa: E402
from test_interpret_view_v1625 import _Shown  # noqa: E402


def _other_than_critical(w):
    crit = w.search_result.critical
    return next(r for r in w.search_result.valid() if r is not crit)


class TestANumberWithItsMethod:
    def test_the_label_of_a_query_of_another_method(self):
        """A query outlives the change of method: its factor was written
        over the name of the method shown."""
        with _Shown() as w:
            w._show_method("bishop_simplified")
            w._selected_result = _other_than_critical(w)
            w._show_method("spencer")
            w._selected_result = w._selected_result or _other_than_critical(w)
            w._selected_result = next(
                r for r in w.results_by_method["bishop_simplified"].valid())
            w._add_factor_label()
            res = w._label_result(w._factor_labels[-1])
            assert res is w.results_by_method["spencer"].critical

    def test_the_curve_is_of_the_method_shown(self):
        with _Shown() as w:
            w._show_method("spencer")
            w._selected_result = next(
                r for r in w.results_by_method["bishop_simplified"].valid())
            mark = _axes(w._lambda_chart()).get_lines()[-1]
            crit = w.search_result.critical
            assert abs(mark.get_ydata()[0] - crit.fos) < 1e-6

    def test_a_surface_of_the_method_shown_is_kept(self):
        with _Shown() as w:
            w._show_method("spencer")
            w._selected_result = _other_than_critical(w)
            assert w._target_of_the_method() is w._selected_result

    def test_under_a_standard_the_curve_is_of_the_over_design_factor(self):
        from types import SimpleNamespace
        with _Shown() as w:
            w._show_method("spencer")
            w.factor_report = SimpleNamespace(applied=True)
            dlg = w._lambda_chart()
            assert dlg.windowTitle().startswith("Over-design factor")
            assert _axes(dlg).get_ylabel() == "Over-design factor"


class TestTheProjectIsNotTouched:
    def test_a_query_ends_the_drawing_tool_left_waiting(self):
        with _Windows() as t:
            i, p = t.interpret, t.project
            before = len(p.annotations)
            for ask in (i._add_query, i._query_slice):
                _entry(i, "Tools", "Draw", "Line").trigger()
                ask()
                _click(i.canvas, (10.0, 10.0), (20.0, 12.0))
                assert len(p.annotations) == before, ask.__name__
                i._leave_query_modes()

    def test_an_interpret_of_the_earlier_model_does_not_undo(self):
        with _Windows() as t:
            i = t.interpret
            texts = [a.text() for a in i._m_edit.actions()]
            assert len(i._history_actions) == 2, texts
            t.main._attach_project(t.main._new_project())
            assert i._history_actions == []
            for act in (t.main._actions["undo"], t.main._actions["redo"]):
                assert act not in i._m_edit.actions()
                assert any(act in m.actions() for m in t.main.findChildren(
                    type(i._m_edit)))


class TestPaper:
    def test_the_values_on_the_surface_are_in_the_ink_of_paper(self):
        from ogr_gui.surface_values import SurfaceValues
        from ogr_gui.themes import apply_theme, current_theme, theme_color
        with _Shown() as w:
            was = current_theme()

            def inks():
                return {i.brush().color().name()
                        for i in w.canvas.scene().items()
                        if getattr(i, "_is_surface_value", False)
                        and hasattr(i, "text")}
            try:
                apply_theme(QApplication.instance(), "dark")
                w._set_surface_values(SurfaceValues())
                assert inks() == {theme_color("ink", "dark")}
                with w.canvas.on_paper():
                    assert inks() == {theme_color("ink", "light")}
                assert inks() == {theme_color("ink", "dark")}
            finally:
                apply_theme(QApplication.instance(), was)

    def test_the_canvas_follows_the_theme_of_the_program(self):
        with _Windows() as t:
            seen = []
            t.interpret.retheme = lambda: seen.append(1)
            t.main._retheme()
            assert seen == [1]


class TestTheSameThingSaidTwice:
    def test_the_rows_dialog_follows_the_reset(self):
        with _Shown() as w:
            dock = w.slice_dock
            dock.choose_rows()
            names = [i.data(Qt.UserRole)
                     for i in dock._rows_dialog._items()][:3]
            dock._rows_dialog.set_shown(names[0], False)
            dock._rows_dialog.set_shown(names[1], False)
            w._reset_view()
            assert dock._rows_dialog.hidden() == set()
            dock._rows_dialog.set_shown(names[2], False)
            assert dock._hidden_rows == {names[2]}

    def test_one_error_code_exports_what_it_draws(self):
        with _Shown() as w:
            reason = next(
                w.invalid_reason(r) for r in w.search_result.evaluations
                if not r.is_valid)
            w.search_result.minima = list(w.search_result.valid())[:2]
            try:
                w._show_minima, w._error_filter = True, reason
                w._refresh_canvas_with_highlights()
                assert len(w._raw_data_rows("visible")) == \
                    w.canvas.last_surface_count
                assert not [i for i in w.canvas.scene().items()
                            if getattr(i, "_is_critical_label", False)]
            finally:
                w.search_result.minima = []

    def test_a_run_of_polylines_has_no_minimum_of_each_centre(self):
        from ogr_gui.dialogs.raw_data_dialog import RawDataDialog
        QApplication.instance() or QApplication([])
        for centres in (True, False):
            dlg = RawDataDialog(["centre_x"], lambda which: [["1"]], "m",
                                centres=centres)
            assert (dlg.cbo_which.findData("per_centre") >= 0) is centres
            dlg.deleteLater()

    def test_the_preview_is_of_the_drawing_one_comes_back_from(self):
        with _Shown() as w:
            w._print_preview()
            dlg, seen = w._print_dialog, []
            dlg.refresh = lambda *a: seen.append(1)
            dlg.isActiveWindow = lambda: True
            dlg.changeEvent(QEvent(QEvent.ActivationChange))
            assert seen
            dlg.close()

    def test_the_corner_legend_is_clear_of_the_ruler_when_it_is_back(self):
        with _Shown() as w:
            w._set_geometry_hidden(True)
            w._legend_place = "bottom_left"
            w._place_legend()
            hidden = w.legend.x()
            w._set_geometry_hidden(False)
            assert w.legend.x() == hidden + w.canvas.RULER_PX[0]

    def test_a_floating_dock_is_put_back(self):
        with _Shown() as w:
            w.results_dock.setFloating(True)
            w._reset_view()
            assert not w.results_dock.isFloating()


class TestTheTipIsWorkedOutWhenAsked:
    def test_not_on_the_move_but_on_the_tooltip(self):
        from PySide6.QtGui import QHelpEvent
        with _Shown() as w:
            canvas, asked = w.canvas, []
            real = canvas.tip_source
            assert real is not None
            canvas.tip_source = lambda x, y: (asked.append((x, y)),
                                              real(x, y))
            at = canvas.mapFromScene(10.0, 3.0)
            canvas.scene_hovered.emit(10.0, 3.0)
            assert asked == []
            canvas.viewportEvent(QHelpEvent(
                QEvent.ToolTip, at, canvas.viewport().mapToGlobal(QPoint(at))))
            assert len(asked) == 1
            assert abs(asked[0][0] - 10.0) < 0.5
            assert canvas.toolTip()
